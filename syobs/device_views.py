"""Graphics and managed-VM pages for SyObs."""
import threading
from ui import Gtk,GLib
from process_view import size
import vms


class GpuPanel(Gtk.Box):
    def __init__(self,chart_type):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,spacing=14)
        self.chart_type=chart_type; self.devices={}
        self.note=Gtk.Label(label='Reading GPU drivers…',xalign=0,wrap=True); self.note.add_css_class('syobs-muted'); self.append(self.note)
    def update(self,values):
        self.note.set_text('Hover graph samples for recorded application contributors. GPU counters are driver-dependent and partial; VRAM ownership is not execution load. Software rendering such as SwiftShader consumes CPU instead.' if values else 'No readable GPU devices found. Missing driver counters are not reported as zero.')
        active={item['id'] for item in values}
        for ident in list(self.devices):
            if ident not in active: self.remove(self.devices.pop(ident)['box'])
        for item in values:
            ident=item['id']
            if ident not in self.devices:
                box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10); self.append(box)
                heading=Gtk.Label(label=item['name'],xalign=0); heading.add_css_class('syobs-heading'); box.append(heading)
                grid=Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,homogeneous=True,min_children_per_line=1,max_children_per_line=1,column_spacing=12,row_spacing=12); box.append(grid)
                usage=self.chart_type('GPU utilization','Hardware graphics / compute load',100,lambda n:f'{n:.0f}%')
                memory=self.chart_type('GPU memory','Dedicated / reserved VRAM',100,lambda n:f'{n:.0f}%')
                grid.insert(usage,-1); grid.insert(memory,-1)
                details=Gtk.Label(xalign=0,wrap=True); details.add_css_class('syobs-muted'); box.append(details)
                self.devices[ident]=dict(box=box,heading=heading,usage=usage,memory=memory,details=details,stamp=None)
            widgets=self.devices[ident]; widgets['heading'].set_text(item['name'])
            if widgets['stamp']==item['time']: continue
            widgets['stamp']=item['time']; used=item['memory_used']; total=item['memory_total']
            widgets['usage'].push(item['time'],[item['usage']],f"{item['usage']:.0f}%" if item['usage'] is not None else 'Unavailable',item.get('usage_details',('Per-application attribution unavailable.',)),item.get('wall_time'))
            widgets['memory'].push(item['time'],[used/total*100 if used is not None and total else None],size(used)+' / '+size(total),item.get('memory_details',('Per-application attribution unavailable.',)),item.get('wall_time'))
            for key in ('usage','memory'):
                widgets[key].contributors[item['time']]=item.get(key+'_contributors',frozenset())
            readings=[f"Driver: {item['driver']}",f"PCI: {ident}"]
            for key,title,unit in [('temperature','Temperature','°C'),('power','Power','W'),('fan','Fan','%')]:
                if item[key] is not None: readings.append(f'{title}: {item[key]:.1f} {unit}')
            if item['shared_used'] is not None: readings.append('Shared/GTT memory: '+size(item['shared_used']))
            if item['error']: readings.append(item['error'])
            widgets['details'].set_text('  ·  '.join(readings))


class VmPanel(Gtk.Box):
    def __init__(self,window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,spacing=14)
        self.window=window; self.closed=False; self.stopping=set(); self.cards={}; self.allow_actions=True
        self.note=Gtk.Label(label='Finding virtual machines…',xalign=0,wrap=True); self.note.add_css_class('syobs-muted'); self.append(self.note)
        self.status=Gtk.Label(xalign=0,wrap=True,selectable=True); self.append(self.status)
    def update(self,values,rows):
        self.note.set_text('VM actions use their manager, not root process signals. Shutdown waits up to two minutes; Force stop cuts power immediately. Neither action deletes virtual disks.' if values else 'No running QEMU virtual machines detected. SyObs currently supports stopping Docker-managed VMs, including Omarchy Windows.')
        active={(vm['pid'],vm['start']) for vm in values}
        for key in list(self.cards):
            if key not in active: self.remove(self.cards.pop(key)['box'])
        metrics={row['pid']:row for row in rows}
        for vm in values:
            key=(vm['pid'],vm['start'])
            if key not in self.cards:
                box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12); box.add_css_class('syobs-card'); self.append(box)
                header=Gtk.Box(spacing=12); box.append(header)
                icon=Gtk.Image.new_from_icon_name('computer-symbolic'); icon.set_pixel_size(32); header.append(icon)
                title=Gtk.Label(xalign=0,hexpand=True); title.add_css_class('syobs-heading'); header.append(title)
                badge=Gtk.Label(label='RUNNING'); badge.add_css_class('syobs-live'); header.append(badge)
                info=Gtk.Label(xalign=0,wrap=True,selectable=True); box.append(info)
                actions=Gtk.Box(spacing=8); box.append(actions)
                shutdown=Gtk.Button(label='Shut down VM…'); shutdown.add_css_class('suggested-action'); actions.append(shutdown)
                force=Gtk.Button(label='Force stop VM…'); force.add_css_class('destructive-action'); actions.append(force)
                widgets=dict(box=box,title=title,info=info,shutdown=shutdown,force=force,vm=vm)
                shutdown.connect('clicked',lambda _,widgets=widgets:self.confirm(widgets['vm'],False))
                force.connect('clicked',lambda _,widgets=widgets:self.confirm(widgets['vm'],True))
                self.cards[key]=widgets
            widgets=self.cards[key]; widgets['vm']=vm; widgets['title'].set_text(vm['label'])
            row=metrics.get(vm['pid'],{}); cpu=row.get('cpu'); memory=row.get('memory',vm['memory'])
            text=f"PID {vm['pid']}  ·  Host memory {size(memory)}  ·  CPU {f'{cpu:.1f}%' if cpu is not None else 'sampling…'}\n"
            text+=('Docker · '+vm['name']+' · '+vm['image']+'\nContainer '+vm['id'][:12] if vm['manager'] else vm['error'])
            widgets['info'].set_text(text)
            enabled=bool(self.allow_actions and vm['manager'] and not vm['error'] and vm['id'] not in self.stopping)
            widgets['shutdown'].set_sensitive(enabled); widgets['force'].set_sensitive(enabled)
    def set_fresh(self,fresh):
        self.allow_actions=fresh
        for widgets in self.cards.values():
            vm=widgets['vm']; enabled=bool(fresh and vm['manager'] and not vm['error'] and vm['id'] not in self.stopping)
            widgets['shutdown'].set_sensitive(enabled); widgets['force'].set_sensitive(enabled)
    def confirm(self,vm,force=False):
        if self.closed or not self.allow_actions or not vm.get('manager') or vm.get('error') or vm['id'] in self.stopping: return
        vm=dict(vm)
        title=('Force stop ' if force else 'Shut down ')+vm['label']+'?'
        warning=('This cuts VM power immediately. Unsaved guest work will be lost and the guest filesystem could be damaged.' if force else 'This starts the container’s normal shutdown handler. Docker waits up to 120 seconds, then forcibly terminates it if needed. Save your work inside the guest first.')
        warning+='\nTarget: '+vm['name']+' ('+vm['id'][:12]+'). Virtual disks are not removed. This uses your existing Docker permissions; no arbitrary root process will be signaled.'
        dialog=Gtk.MessageDialog(transient_for=self.window,modal=True,buttons=Gtk.ButtonsType.NONE,text=title,secondary_text=warning)
        dialog.add_button('Cancel',Gtk.ResponseType.CANCEL)
        button=dialog.add_button('Force stop VM' if force else 'Shut down VM',Gtk.ResponseType.OK)
        button.add_css_class('destructive-action' if force else 'suggested-action'); dialog.set_default_response(Gtk.ResponseType.CANCEL)
        entry=None
        if force:
            entry=Gtk.Entry(placeholder_text='Type '+vm['name']+' to confirm')
            entry.set_margin_top(10); dialog.get_content_area().append(entry); button.set_sensitive(False)
            entry.connect('changed',lambda widget:button.set_sensitive(widget.get_text()==vm['name']))
        def response(dialog,code):
            if code==Gtk.ResponseType.OK and force and entry.get_text()!=vm['name']: return
            dialog.destroy()
            if code!=Gtk.ResponseType.OK: return
            self.stopping.add(vm['id']); self.status.set_text(('Force stopping ' if force else 'Shutting down ')+vm['label']+'…')
            def work():
                try: report=vms.stop(vm,force)
                except Exception as exc: report='VM action failed: '+str(exc)
                def done():
                    self.stopping.discard(vm['id'])
                    if self.closed: return False
                    self.status.set_text(report)
                    result=Gtk.MessageDialog(transient_for=self.window,modal=True,buttons=Gtk.ButtonsType.OK,text=report)
                    result.connect('response',lambda dialog,_:dialog.destroy()); result.present(); return False
                GLib.idle_add(done)
            threading.Thread(target=work,daemon=True).start()
        dialog.connect('response',response); dialog.present()
