"""Compact operator-oriented SyObs shell; no slow probes on the UI thread."""
import time
import os
import threading
from ui import Gtk,GLib,Gdk,state_dir,load,save
from gi.repository import GdkPixbuf
from process_view import ProcessPanel
from device_views import GpuPanel,VmPanel
from sampling import Sampler
import gpu
import vms
import processes
import window_picker
from attribution import system_details,contributor_ids


def build_dashboard(w,sample,Chart,cpu_percent,transfer_rates,human_bytes):
    w.set_default_size(1280,880)
    css=Gtk.CssProvider(); css.load_from_data(b'''
      .syobs-root { background: #1b1e24; color: #e5e9ef; }
      .syobs-sidebar { background: #13161b; padding: 18px 10px; border-right: 1px solid #30353e; }
      .syobs-brand { font-size: 22px; font-weight: bold; padding: 0 8px 20px; }
      .syobs-nav { border-radius: 4px; padding: 10px 8px; color: #bcc5d1; }
      .syobs-nav-active { background: #303b4b; color: #ffffff; }
      .syobs-page-title { font-size: 20px; font-weight: bold; }
      .syobs-heading { font-size: 13px; font-weight: bold; }
      .syobs-value { color: #e7edf7; font-size: 15px; font-weight: bold; }
      .syobs-muted { color: #a9b2c0; font-size: 11px; }
      .syobs-alert { color: #bcc6d5; font-size: 11px; padding: 4px 8px; }
      .syobs-card { background: #20252d; border: 1px solid #373e49; border-radius: 4px; padding: 12px; }
      .syobs-live { color: #8fdeab; font-weight: bold; font-size: 11px; }
      .syobs-stale { color: #ffc47c; }
      .syobs-status { border-top: 1px solid #383f49; padding-top: 8px; font-size: 11px; color: #acb8c8; }
    '''); Gtk.StyleContext.add_provider_for_display(w.get_display(),css,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    w.add_css_class('syobs-root')
    while w.box.get_first_child(): w.box.remove(w.box.get_first_child())
    w.box.set_orientation(Gtk.Orientation.HORIZONTAL); w.box.set_spacing(0)
    for side in ('top','bottom','start','end'): getattr(w.box,'set_margin_'+side)(0)
    rail=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5); rail.set_size_request(0,-1); rail.add_css_class('syobs-sidebar'); w.box.append(rail)
    brand=Gtk.Label(label='S',xalign=0); brand.add_css_class('syobs-brand'); rail.append(brand)
    body=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=9,hexpand=True,vexpand=True)
    for side in ('top','bottom','start','end'): getattr(body,'set_margin_'+side)(14)
    w.box.append(body)
    header=Gtk.Box(spacing=8); body.append(header)
    title=Gtk.Label(label='Tasks',xalign=0,hexpand=True,ellipsize=3); title.add_css_class('syobs-page-title'); header.append(title)
    w.toolbar=header
    title.set_tooltip_text('Drag to move the window')
    move=Gtk.GestureClick(button=1)
    def begin_move(gesture,count,x,y):
        event=gesture.get_current_event()
        surface=w.get_surface()
        if event and isinstance(surface,Gdk.Toplevel):
            surface.begin_move(event.get_device(),1,event.get_position()[1],event.get_position()[2],event.get_time())
    move.connect('pressed',begin_move); title.add_controller(move)
    pause=w.button('Pause',lambda:toggle_pause(),header); pause.set_tooltip_text('Pause / resume sampling · Ctrl+P')
    interval=Gtk.DropDown.new_from_strings(['1 s','2 s','5 s']); interval.set_tooltip_text('Task/system sampling interval'); header.append(interval)
    w.button('Refresh',lambda:controller.refresh(),header).set_tooltip_text('Refresh once, even while paused · F5')
    picker=Gtk.Button()
    picker.set_child(Gtk.Image.new_from_icon_name('find-location-symbolic'))
    picker.set_tooltip_text('Hold this icon, drag to the app or popup, then release')
    header.append(picker)
    picker_status=Gtk.Label(label='Hold · drag over a window · release (20s)',xalign=0)
    picker_status.add_css_class('syobs-muted'); picker_status.set_visible(False)
    header.append(picker_status)
    tasks=ProcessPanel(w); graphics=GpuPanel(Chart); virtual=VmPanel(w)
    picking={'watcher':None,'timer':None,'window_cursor':None,'picker_cursor':None}
    def targeting_cursor():
        fallback=Gdk.Cursor.new_from_name('crosshair',None)
        try:
            theme=Gtk.IconTheme.get_for_display(w.get_display())
            icon=theme.lookup_icon('find-location-symbolic',None,32,1,Gtk.TextDirection.NONE,Gtk.IconLookupFlags.FORCE_REGULAR)
            file=icon.get_file()
            if not file or not file.get_path(): return fallback
            pixbuf=GdkPixbuf.Pixbuf.new_from_file_at_scale(file.get_path(),32,32,True)
            texture=Gdk.Texture.new_for_pixbuf(pixbuf)
            return Gdk.Cursor.new_from_texture(texture,texture.get_width()//2,texture.get_height()//2,fallback)
        except (GLib.Error,TypeError): return fallback
    def stop_picker(message=None):
        timer=picking['timer']; picking['timer']=None
        if timer: GLib.source_remove(timer)
        watcher=picking['watcher']; picking['watcher']=None
        if watcher: watcher.stop()
        picker_status.set_visible(False)
        w.set_cursor(picking['window_cursor']); picker.set_cursor(picking['picker_cursor'])
        picking['window_cursor']=None; picking['picker_cursor']=None
        picker.remove_css_class('suggested-action')
        if message: w.message.set_text(message)
    def complete_target(item):
        if not picking['watcher'] or tasks.closed: return False
        stop_picker()
        if not item or item.get('pid')==os.getpid() or type(item.get('pid')) is not int:
            w.message.set_text('No other window was under the cursor at release. Try again.')
        elif tasks.select_window_pid(item['pid']):
            w.message.set_text('Selected '+str(item.get('title') or 'window')+' in Tasks.')
        else:
            w.message.set_text('That window’s process is not in the sampled task list. Refresh and try again.')
        return False
    def start_drag(gesture, count, x, y):
        if picking['watcher']: return
        watcher=window_picker.DragWatcher(lambda item:GLib.idle_add(complete_target,item))
        try: watcher.start()
        except (OSError,RuntimeError) as error:
            w.message.set_text(str(error)); return
        picking['watcher']=watcher
        picking['window_cursor']=w.get_cursor(); picking['picker_cursor']=picker.get_cursor()
        cursor=targeting_cursor(); w.set_cursor(cursor); picker.set_cursor(cursor)
        picker.add_css_class('suggested-action'); picker_status.set_visible(True)
        def timed_out():
            picking['timer']=None
            stop_picker('Window targeting timed out; nothing was selected.')
            return False
        picking['timer']=GLib.timeout_add_seconds(20,timed_out)
        w.message.set_text('Keep holding, drag onto an app or popup, then release. Hovering does not select.')
    def release_drag(gesture, count, x, y):
        if not picking['watcher']: return
        # GTK's implicit Wayland pointer grab may deliver the release here
        # instead of to Hyprland's non-consuming release binding. Either path
        # resolves the compositor cursor position; only the first can select.
        def inspect():
            try: item=window_picker.window_at_pointer()
            except RuntimeError: item=None
            GLib.idle_add(complete_target,item)
        threading.Thread(target=inspect,daemon=True).start()
    drag=Gtk.GestureClick(button=1)
    drag.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
    drag.connect('pressed',start_drag)
    drag.connect('released',release_drag)
    picker.add_controller(drag)
    tasks.vm_panel=virtual
    tasks.remove(tasks.summary); body.append(tasks.summary)
    tasks.remove(tasks.alert); body.append(tasks.alert)
    pages=Gtk.Stack(vexpand=True,hexpand=True); pages.set_hhomogeneous(False); pages.set_vhomogeneous(False); body.append(pages)
    dashboard=Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL,wide_handle=True)
    dashboard.set_start_child(tasks)
    layout_path=state_dir('syobs')/'layout.json'
    try:
        ratio=float(load(layout_path,{}).get('dashboard_split',0.6))
        if not 0.1 <= ratio <= 0.9: ratio=0.6
    except (OSError,ValueError,TypeError,AttributeError): ratio=0.6
    split={'ratio':ratio,'ready':False,'restoring':False}
    def restore_split(*_):
        width=dashboard.get_width()
        if width>1:
            split['restoring']=True; dashboard.set_position(round(width*split['ratio'])); split['restoring']=False; split['ready']=True
            return False
        return True
    def split_changed(*_):
        width=dashboard.get_width()
        if split['ready'] and not split['restoring'] and pages.get_visible_child_name()=='dashboard' and width>1:
            split['ratio']=max(0.1,min(0.9,dashboard.get_position()/width))
    dashboard.connect('notify::position',split_changed)
    dashboard.add_tick_callback(lambda *_:restore_split())
    dashboard.set_shrink_start_child(True); dashboard.set_shrink_end_child(True)
    chart_column=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12)
    chart_scroll=Gtk.ScrolledWindow(hexpand=True,vexpand=True)
    chart_scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC); chart_scroll.set_child(chart_column)
    dashboard.set_end_child(chart_scroll); pages.add_named(dashboard,'dashboard')
    task_page=Gtk.Box(orientation=Gtk.Orientation.VERTICAL); pages.add_named(task_page,'tasks')
    system=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12)
    graph_controls=Gtk.Box(spacing=8); system.append(graph_controls)
    graph_controls.append(Gtk.Label(label='History',xalign=0))
    history=Gtk.DropDown.new_from_strings(['2 minutes','5 minutes','10 minutes']); graph_controls.append(history)
    w.button('Clear history',lambda:clear_history(),graph_controls)
    charts={
        'cpu':Chart('Processor','Blue · total CPU',100,lambda n:f'{n:.0f}%'),
        'memory':Chart('Memory & swap','Blue · memory    Purple · swap',100,lambda n:f'{n:.0f}%'),
        'network':Chart('Network','Blue · receive    Purple · send',formatter=lambda n:human_bytes(n)+'/s'),
        'disk':Chart('Storage I/O','Blue · read    Purple · write',formatter=lambda n:human_bytes(n)+'/s'),
        'temperature':Chart('Temperature','Blue · hottest exposed sensor',formatter=lambda n:f'{n:.0f} °C'),
        'load':Chart('Load averages','Blue · 1 min    Purple · 5 min    Green · 15 min'),
    }
    grid=Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,homogeneous=True,min_children_per_line=1,max_children_per_line=1,column_spacing=10,row_spacing=10); system.append(grid)
    for chart in charts.values(): grid.insert(chart,-1)
    details=Gtk.Label(xalign=0,wrap=True,selectable=True); details.add_css_class('syobs-muted'); system.append(details)
    standalone={}
    for name,panel in [('performance',system),('graphics',graphics),('vms',virtual)]:
        scroll=Gtk.ScrolledWindow(vexpand=True,hexpand=True); scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC); scroll.set_child(panel); pages.add_named(scroll,name); standalone[name]=scroll
    names=[('dashboard','Dashboard','view-grid-symbolic'),('tasks','Tasks','view-list-symbolic'),('performance','System','utilities-system-monitor-symbolic'),('graphics','Graphics','video-display-symbolic'),('vms','Virtual machines','computer-symbolic')]
    navigation={}; nav_labels=[]
    for name,label,icon in names:
        button=Gtk.Button(); button.add_css_class('flat'); button.add_css_class('syobs-nav')
        content=Gtk.Box(spacing=8); content.append(Gtk.Image.new_from_icon_name(icon))
        nav_label=Gtk.Label(label=label,xalign=0); nav_label.set_visible(False); content.append(nav_label); nav_labels.append(nav_label); button.set_child(content)
        button.set_tooltip_text(label)
        button.connect('clicked',lambda _,name=name:pages.set_visible_child_name(name)); rail.append(button); navigation[name]=button
    expanded=False
    def toggle_navigation():
        nonlocal expanded
        expanded=not expanded
        for label in nav_labels: label.set_visible(expanded)
        brand.set_text('SyObs' if expanded else 'S')
        toggle.set_tooltip_text('Collapse navigation' if expanded else 'Expand navigation')
    toggle=Gtk.Button.new_from_icon_name('sidebar-show-symbolic')
    toggle.set_tooltip_text('Expand navigation'); toggle.connect('clicked',lambda _:toggle_navigation()); rail.prepend(toggle)
    rail.append(Gtk.Box(vexpand=True))
    help_button=w.button('?',lambda:help_dialog(),rail); help_button.add_css_class('flat'); help_button.set_tooltip_text('Help / keyboard shortcuts · F1')
    version=Gtk.Label(label='0.6',xalign=0); version.add_css_class('syobs-muted'); rail.append(version)
    def page_changed(*_):
        active=pages.get_visible_child_name()
        split['ready']=False
        # A single set of live widgets/history is shared between the views.
        if tasks.get_parent()==dashboard: dashboard.set_start_child(None)
        elif tasks.get_parent()==task_page: task_page.remove(tasks)
        (dashboard.set_start_child if active=='dashboard' else task_page.append)(tasks)
        for name,panel in [('performance',system),('graphics',graphics)]:
            if panel.get_parent()==chart_column: chart_column.remove(panel)
            else: standalone[name].set_child(None)
            if active=='dashboard': chart_column.append(panel)
            else: standalone[name].set_child(panel)
        for name,button in navigation.items():
            if name==active: button.add_css_class('syobs-nav-active')
            else: button.remove_css_class('syobs-nav-active')
        title.set_text(dict((name,label) for name,label,_ in names).get(active,'SyObs'))
        if active=='dashboard':
            split['ready']=False
            dashboard.add_tick_callback(lambda *_:restore_split())
    pages.connect('notify::visible-child-name',page_changed); page_changed()
    tasks.open_tasks=lambda:pages.set_visible_child_name('dashboard')
    tasks.open_gpu=lambda:pages.set_visible_child_name('graphics')
    w.message=Gtk.Label(label='Connecting to local telemetry…',xalign=0,ellipsize=3); w.message.add_css_class('syobs-status'); body.append(w.message)
    w.process_panel=tasks; w.gpu_panel=graphics; w.vm_panel=virtual; w.pages=pages
    w.chart_widgets=charts; w.tasks_count=0
    def all_charts():
        return list(charts.values())+[device[key] for device in graphics.devices.values() for key in ('usage','memory')]
    def clear_history():
        for chart in all_charts(): chart.clear()
    def history_changed(*_):
        seconds=[120,300,600][history.get_selected()]
        for chart in all_charts():
            if chart.seconds!=seconds: chart.seconds=seconds; chart.area.queue_draw()
    history.connect('notify::selected',history_changed)
    def render(s,old):
        tasks.update(s,old); graphics.update(s['gpus']); virtual.update(s['vms'],tasks.raw)
        history_changed(); w.tasks_count+=1
        stamp=s['time']; wall=s.get('wall_time',time.time()); cpu=cpu_percent(s['cpu'],old['cpu']) if old else None
        groups=processes.group_applications(tasks.raw)
        context=system_details(groups,stamp-old['time'] if old else 0)
        for chart in all_charts(): chart.on_contributors=tasks.highlight_contributors
        charts['cpu'].push(stamp,[cpu],f'{cpu:.1f}%' if cpu is not None else 'Sampling…',context['cpu'],wall)
        m=s['memory']; used=m['MemTotal']-m['MemAvailable']; swap=m['SwapTotal']-m['SwapFree']
        charts['memory'].push(stamp,[used/m['MemTotal']*100,swap/m['SwapTotal']*100 if m['SwapTotal'] else None],human_bytes(used)+' / '+human_bytes(m['MemTotal']),('Swap used: '+human_bytes(swap),*context['memory']),wall)
        dt=stamp-old['time'] if old else 0
        for key in ('network','disk'):
            data_key='disks' if key=='disk' else key
            rates=transfer_rates(s[data_key],old[data_key],dt,('lo',)) if old else [None,None]
            label='↓ '+human_bytes(rates[0])+'/s  ↑ '+human_bytes(rates[1])+'/s' if old else 'Sampling…'
            if not s[data_key]: rates=[None,None]; label='Unavailable'
            charts[key].push(stamp,rates,label,context[key],wall)
        temp=max((v for _,v in s['temps']),default=None)
        charts['temperature'].push(stamp,[temp],f'{temp:.1f} °C' if temp is not None else 'No sensors',context['temperature'],wall)
        charts['load'].push(stamp,s['load'],' / '.join(f'{v:.2f}' for v in s['load']),context['load'],wall)
        for key,chart in charts.items():
            fields={'cpu':('cpu',),'memory':('memory',),'disk':('read','write'),'temperature':('cpu',),'load':('cpu',)}.get(key,())
            chart.contributors[stamp]=frozenset(identity for field in fields for identity in contributor_ids(groups,field))
        cores=[]
        if old:
            for name,counters in s['processors'].items():
                if name=='cpu' or name not in old['processors']: continue
                value=cpu_percent(counters,old['processors'][name])
                if value is not None: cores.append(name+f' {value:.0f}%')
        details.set_text('Per core: '+(' · '.join(cores) or 'sampling…')+'\n'+ ' · '.join(f'{name}: {value:.0f} °C' for name,value in s['temps'])+f"\nUptime {s['uptime']/3600:.1f} hours · Memory available {human_bytes(m['MemAvailable'])} · Swap used {human_bytes(swap)}")
    def health(state):
        wide=w.get_width()>=1050
        for key in ('disk','temperature'): tasks.cards[key].get_parent().set_visible(wide)
        ages=state['ages']; errors=state['errors']; age=ages.get('system',float('inf'))
        limit=30 if state['paused'] else max(3,controller.interval*3)
        fresh=age<=limit and 'system' not in errors
        if fresh!=tasks.data_fresh: tasks.data_fresh=fresh; tasks.selected_changed()
        vm_fresh=ages.get('vms',float('inf'))<=15 and 'vms' not in errors
        if vm_fresh!=virtual.allow_actions:
            virtual.set_fresh(vm_fresh); tasks.selected_changed()
        state_text='PAUSED' if state['paused'] else 'LIVE' if fresh else 'WAITING / STALE'
        text=state_text+'  ·  '+ '  ·  '.join(label+(': '+f'{ages[key]:.0f}s ago' if key in ages else ': waiting') for key,label in [('system','Tasks'),('gpu','GPU'),('vms','VM')])
        if errors: text+='  ·  '+next(iter(errors.values()))
        w.message.set_text(text); w.message.set_tooltip_text(text+'\nF5 refreshes once. Stop actions require fresh data and revalidate target identity.')
        if fresh: w.message.remove_css_class('syobs-stale')
        else: w.message.add_css_class('syobs-stale')
    controller=Sampler(lambda:sample(False),gpu.sample,vms.sample,GLib.idle_add,render,health)
    w.sampler=controller
    interval.connect('notify::selected',lambda drop,_:setattr(controller,'interval',[1,2,5][drop.get_selected()]))
    def toggle_pause():
        controller.pause(not controller.paused); pause.set_label('Resume' if controller.paused else 'Pause')
        for chart in all_charts(): chart.push(time.monotonic(),[None],'Paused' if controller.paused else 'Resuming…')
    def search(): pages.set_visible_child_name('tasks'); tasks.search.grab_focus()
    def help_dialog():
        dialog=Gtk.MessageDialog(transient_for=w,modal=True,buttons=Gtk.ButtonsType.OK,text='SyObs — quick reference',secondary_text='Ctrl+1…5: Dashboard / Tasks / System / Graphics / Virtual machines\nCtrl+F: search · Ctrl+P: pause/resume · F5: refresh once\nF9: confirm End task · F1: this help\n\nClick CPU or Memory in the status strip, or a column heading, to sort. Selection stays attached to the same task as rows reorder.\n\nCPU 100% means all logical cores. RSS can count shared pages more than once. — means unavailable; ≥ means a partial group total. Hardware GPU usage does not include CPU-based software rendering.\n\nEnd task sends SIGTERM; Force stop sends SIGKILL and may lose work. VM shutdown uses Docker with a 120-second force timeout; VM Force stop requires typing its container name. Root processes otherwise stay read-only.\n\nNo automatic remediation. No cloud uploads. Command lines can contain secrets. This is an operator tool, not a certified high-availability or safety-critical controller.')
        dialog.connect('response',lambda dialog,_:dialog.destroy()); dialog.present()
    shortcuts=Gtk.ShortcutController(); shortcuts.set_scope(Gtk.ShortcutScope.MANAGED)
    def end_selected():
        if pages.get_visible_child_name() in ('dashboard','tasks'): tasks.confirm(False)
        else: pages.set_visible_child_name('tasks')
    actions=[('<Control>f',search),('<Control>p',toggle_pause),('F5',controller.refresh),('F9',end_selected),('F1',help_dialog)]
    actions += [('<Control>'+str(i+1),lambda name=name:pages.set_visible_child_name(name)) for i,(name,_,_) in enumerate(names)]
    for accelerator,action in actions:
        shortcuts.add_shortcut(Gtk.Shortcut.new(Gtk.ShortcutTrigger.parse_string(accelerator),Gtk.CallbackAction.new(lambda *_,action=action:(action(),True)[1])))
    w.add_controller(shortcuts)
    timer=GLib.timeout_add(250,controller.tick)
    closing={'confirmed':False,'dialog':False}
    def shutdown():
        try: save(layout_path,{'dashboard_split':split['ratio']})
        except OSError: pass
        controller.close(); tasks.closed=True; virtual.closed=True; stop_picker(); GLib.source_remove(timer)
    def close(_):
        if (tasks.stopping or virtual.stopping) and not closing['confirmed']:
            if closing['dialog']: return True
            closing['dialog']=True
            dialog=Gtk.MessageDialog(transient_for=w,modal=True,buttons=Gtk.ButtonsType.OK_CANCEL,text='Close while stop operations are running?',secondary_text='Closing SyObs does not cancel signals or VM shutdown requests already sent. The result may no longer be shown here.')
            dialog.set_default_response(Gtk.ResponseType.CANCEL)
            def response(dialog,code):
                dialog.destroy(); closing['dialog']=False
                if code==Gtk.ResponseType.OK: closing['confirmed']=True; w.close()
            dialog.connect('response',response); dialog.present(); return True
        shutdown(); return False
    w.connect('close-request',close); controller.tick()
