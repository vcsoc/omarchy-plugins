"""Installr: signed VCSoc plugin discovery and management."""
from pathlib import Path
from ui import Gtk, Gio, launch, state_dir, load, save
import core


def installation_state(item):
    return 'installed' if any(item.get(key) for key in ('installed', 'modifiedInstalled', 'legacyInstalled')) else 'not installed'


def slide_complete(distance, travel):
    return travel > 0 and distance >= travel * 0.95


def uninstall_slider(on_confirm, on_cancel):
    box=Gtk.Box(spacing=6, valign=Gtk.Align.CENTER)
    track=Gtk.Fixed(); track.set_size_request(220,38)
    track.add_css_class('installr-uninstall-track')
    hint=Gtk.Label(label='slide to uninstall →')
    track.put(hint,44,10)
    handle=Gtk.Button(label='›'); handle.set_size_request(38,38)
    handle.add_css_class('installr-uninstall-handle')
    handle.set_tooltip_text('Drag all the way right to back up and uninstall. A click alone does nothing.')
    track.put(handle,0,0)
    drag=Gtk.GestureDrag(); drag.set_button(1)
    drag.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
    progress={'distance':0,'travel':0}
    def begin(*_):
        progress.update(distance=0,travel=max(0,track.get_width()-handle.get_width()))
        drag.set_state(Gtk.EventSequenceState.CLAIMED)
    def update(_,x,y):
        progress['distance']=max(0,min(x,progress['travel']))
        track.move(handle,progress['distance'],0)
    def end(_,x,y):
        confirmed=slide_complete(progress['distance'],progress['travel'])
        track.move(handle,0,0)
        if confirmed: on_confirm()
    def cancel(*_):
        progress['distance']=0; track.move(handle,0,0)
    drag.connect('drag-begin',begin); drag.connect('drag-update',update)
    drag.connect('drag-end',end); drag.connect('cancel',cancel)
    handle.add_controller(drag)
    box.append(track)
    cancel_button=Gtk.Button(label='×'); cancel_button.set_tooltip_text('Cancel uninstall')
    cancel_button.connect('clicked',lambda _:on_cancel()); box.append(cancel_button)
    outer=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3,valign=Gtk.Align.CENTER)
    note=Gtk.Label(label='Close app first · backup required',xalign=0)
    note.add_css_class('installr-uninstall-note'); outer.append(note); outer.append(box)
    return outer


def status_pill(item, on_install=None, on_uninstall=None):
    state=installation_state(item)
    if state=='installed':
        pill=Gtk.Button(label='installed', valign=Gtk.Align.CENTER)
        enabled=bool(on_uninstall and (item.get('source') or item.get('installed')))
        pill.set_sensitive(enabled)
        pill.set_tooltip_text('Click to reveal slide-to-uninstall. A backup is required before removal.' if enabled else 'Provide a verified release before uninstalling modified code.')
    else:
        pill=Gtk.Button(label='install', valign=Gtk.Align.CENTER)
        enabled=bool(item.get('source') and on_install)
        pill.set_sensitive(enabled)
        pill.set_tooltip_text('Install this plugin…' if enabled else 'A verified source release is required to install.')
        if enabled: pill.connect('clicked',lambda _:on_install())
    pill.add_css_class('installr-status-pill')
    pill.add_css_class('installr-installed' if state=='installed' else 'installr-not-installed')
    if state=='installed' and enabled:
        stack=Gtk.Stack(valign=Gtk.Align.CENTER)
        stack.set_hhomogeneous(False); stack.set_vhomogeneous(False)
        stack.add_named(pill,'status')
        def reset(): stack.set_visible_child_name('status')
        def confirm(): reset(); on_uninstall()
        stack.add_named(uninstall_slider(confirm,reset),'confirm')
        pill.connect('clicked',lambda _:stack.set_visible_child_name('confirm'))
        return stack
    return pill


def build(w):
    css=Gtk.CssProvider()
    css.load_from_data(b'''
        .installr-status-pill { border-radius: 999px; padding: 5px 12px; font-weight: bold; }
        .installr-installed { background-color: #174d35; color: #c5f5d7; }
        .installr-not-installed { background-color: #303b4d; color: #e1e8f2; }
        .installr-uninstall-track { border-radius: 999px; background-color: #4d252a; color: #ffdce0; }
        .installr-uninstall-handle { border-radius: 999px; background: #b52c42; color: white; font-weight: bold; }
        .installr-uninstall-note { font-size: 10px; color: #ffb4bf; }
    ''')
    Gtk.StyleContext.add_provider_for_display(w.get_display(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    prefs=state_dir('installr')/'preferences.json'
    settings=load(prefs,{})
    root=w.entry('Plugin library folder (scanned recursively)')
    saved_library = settings.get('library', '')
    root.set_text(saved_library if saved_library and Path(saved_library).is_dir() else str(core.default_library()))
    entries=[]; checks={}
    def scan():
        library=Path(root.get_text()).expanduser()
        if not library.is_dir(): raise ValueError('Choose an existing library folder')
        save(prefs,{'library':str(library.resolve())})
        w.job(lambda:core.discover(library),render)
    def render(values):
        entries[:]=values; checks.clear(); w.clear()
        for item in values:
            installed=item.get('installed') or item.get('modifiedInstalled') or item.get('legacyInstalled')
            status='Signed installed release' if item.get('installed') else 'Modified / unsigned installed copy' if installed else 'Not installed'
            source=' · signed source available' if item.get('source') else ''
            row=w.row(item['name']+'\n'+status+source+'\n'+'\n'.join(item['problems']))
            row.append(status_pill(item,lambda item=item:operate('install',[item]),
                                   lambda item=item:operate('uninstall',[item],slide_confirmed=True)))
            check=Gtk.CheckButton(label='Select'); row.prepend(check); checks[item['id']]=check
            if not item.get('source') and not item.get('installed') and not item.get('modifiedInstalled'): check.set_sensitive(False)
        w.message.set_text(str(len(values))+' releases found. Select plugins, then choose an action.')
    w.button('Scan',scan)
    actions=Gtk.Box(spacing=8); w.box.insert_child_after(actions,w.toolbar)
    def select_all():
        for check in checks.values():
            if check.get_sensitive(): check.set_active(True)
    w.button('Select all',select_all,actions)
    w.button('Select none',lambda:[c.set_active(False) for c in checks.values()],actions)
    def operate(action, selected_items=None, slide_confirmed=False):
        if getattr(w,'busy',False):
            w.message.set_text('An operation is already running. Please wait.'); return
        selected=selected_items if selected_items is not None else [e for e in entries if checks[e['id']].get_active()]
        if not selected: raise ValueError('Select one or more plugins first.')
        warning={'install':'Install scripts run with your user permissions. Existing installations will be skipped; update by backing up and uninstalling first.',
                 'uninstall':'Close the applications first. Selected installed plugins will be removed. Backups are made before removal; removal stops if backup fails. User data is retained by normal uninstallers.',
                 'backup':'Backups are PRIVATE but NOT ENCRYPTED. They may contain API keys, clipboard text, screenshots, and shared settings. No restore or scripts will run.'}[action]
        title=action.title()+' '+selected[0]['name']+'?' if len(selected)==1 else action.title()+' '+str(len(selected))+' selected plugins?'
        def response(dialog,response):
            if dialog: dialog.destroy()
            if response!=Gtk.ResponseType.OK: return
            if getattr(w,'busy',False):
                w.message.set_text('An operation is already running. Please try again when it finishes.'); return
            def work():
                results=[]
                for item in selected:
                    installed=item.get('installed') or item.get('modifiedInstalled') or item.get('legacyInstalled')
                    directory=item.get('source') or item.get('installed')
                    try:
                        if action=='install':
                            if installed: results.append(item['name']+': skipped (already installed)'); continue
                            if not directory: raise ValueError('No verified source')
                            result=core.install(directory)
                        elif action=='uninstall':
                            if not installed: results.append(item['name']+': skipped (not installed)'); continue
                            if not directory: raise ValueError('Modified code cannot be executed; provide a signed source release')
                            archive=core.backup(directory)
                            result=core.uninstall(directory)+'\nBackup: '+archive
                        else:
                            directory=directory or item.get('modifiedInstalled')
                            if not directory: raise ValueError('No trusted backup metadata')
                            result=core.backup(directory)
                        results.append(item['name']+': '+result)
                    except Exception as error: results.append(item['name']+': FAILED: '+str(error))
                report='\n\n'.join(results)
                output=state_dir('installr')/'last-operation.txt'; output.write_text(report); output.chmod(0o600)
                return report
            def done(report):
                # Re-read installation state so pills reflect successful and
                # failed operations, rather than optimistically changing them.
                checks.clear(); entries.clear()
                library=Path(root.get_text()).expanduser()
                def refreshed(values):
                    render(values)
                    w.row('Last operation results\n'+report)
                    w.message.set_text('Installation status refreshed. Operation results are below the app list.')
                w.job(lambda:core.discover(library),refreshed)
            w.job(work,done)
        if action=='uninstall' and slide_confirmed:
            response(None,Gtk.ResponseType.OK)
        else:
            dialog=Gtk.MessageDialog(transient_for=w,modal=True,buttons=Gtk.ButtonsType.OK_CANCEL,text=title,secondary_text=warning)
            dialog.connect('response',response); dialog.present()
    for action in ('install','uninstall','backup'): w.button(action.title()+' selected',lambda action=action:operate(action),actions)
    def open_backups():
        directory=state_dir('installr')/'backups'; directory.mkdir(exist_ok=True,mode=0o700)
        w.job(lambda:core.command(['xdg-open',str(directory)]))
    w.button('Backups folder',open_backups,actions)
    w.label('Trust: VCSoc Ed25519 public key SHA256 '+core.digest(core.TRUSTED_KEY))
    w.label('Scans this library and installed Omarchy plugins. Only matching signatures are trusted. Modified installed copies can be backed up, but their scripts cannot run. Source projects are siblings of Installr in this repository.')
    scan()

if __name__=='__main__':
    import sys
    if '--self-test' in sys.argv:
        # Read-only packaging check: no installs, captures, or user configuration.
        from ui import GLib, Window
        import os, tempfile, time
        app=Gtk.Application(application_id='org.omarchy.community.installrselftest')
        app.register(None)
        with tempfile.TemporaryDirectory(prefix='installr-test-data-') as data:
            os.environ['XDG_DATA_HOME']=data
            window=Window(app,'Installr self-test')
            # GTK focus teardown needs a native surface once rows contain
            # stacked interactive controls. Realize without presenting.
            window.realize()
            build(window)
            context=GLib.MainContext.default()
            deadline=time.monotonic()+30
            while getattr(window,'busy',False) and time.monotonic()<deadline:
                while context.pending(): context.iteration(False)
                time.sleep(0.01)
            if '13 releases found' not in window.message.get_text():
                raise RuntimeError(window.message.get_text())
            # Cover installed controls even on a machine with no plugins.
            probe=status_pill({'installed':'/self-test-only'},on_uninstall=lambda:None)
            window.rows.append(probe)
            probe.get_child_by_name('status').emit('clicked')
            if probe.get_visible_child_name()!='confirm': raise RuntimeError('Uninstall slider did not open')
            probe.set_visible_child_name('status')
            releases=core.discover(core.default_library())
            trusted=[item for item in releases if item.get('source')]
            if len(trusted)!=13: raise RuntimeError('Expected 13 verified bundled plugins, found '+str(len(trusted)))
            print('PASS: full GTK '+str(Gtk.get_major_version())+'.'+str(Gtk.get_minor_version())+' UI initialized; 13 signed releases verified; OpenSSL available.')
            window.destroy()
    elif '--cli' in sys.argv:
        sys.argv.remove('--cli'); core.main()
    else:
        launch('installr','Installr — VCSoc Plugins',build)
