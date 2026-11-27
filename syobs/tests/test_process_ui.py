"""Optional display test: SYOBS_GTK_TESTS=1 python3 -m unittest discover -s syobs/tests."""
import os
import sys
import time
import unittest
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ui import Gtk,GLib,Window
from process_view import ProcessPanel,TREE,GROUPED,FLAT
import processes
import vms
from device_views import VmPanel


def menu_labels(menu):
    model=menu.get_menu_model()
    sections=[model.get_item_link(i,'section') for i in range(model.get_n_items())]
    return [[section.get_item_attribute_value(i,'label',None).get_string()
             for i in range(section.get_n_items())] for section in sections]


@unittest.skipUnless(os.environ.get('SYOBS_GTK_TESTS')=='1','requires a GTK display')
class ProcessUiTests(unittest.TestCase):
    def test_sort_filter_selection_and_cancel_are_safe(self):
        application=Gtk.Application(application_id='org.vcsoc.syobstasktest'); application.register(None)
        window=Window(application,'SyObs task UI test'); panel=ProcessPanel(window); window.rows.append(panel); window.present()
        context=GLib.MainContext.default()
        def pump():
            deadline=time.monotonic()+.2
            while time.monotonic()<deadline:
                while context.pending(): context.iteration(False)
                time.sleep(.005)
        def task(pid,ticks):
            return dict(pid=pid,ppid=1,start=20,uid=os.getuid(),user='test',name=f'Task {pid}',label=f'Task {pid}',exe=f'/test/{pid}',command=f'/test/{pid}',ticks=ticks,memory=1024,io=(0,0),threads=1,state='S')
        old={111111:task(111111,0),222222:task(222222,0)}
        try:
            panel.raw=processes.metrics({111111:task(111111,50),222222:task(222222,1)},old,1,cpus=4); panel.populate(); pump()
            panel.selection.set_selected(0); selected=panel.selection.get_selected_item()
            self.assertEqual(selected.payload['pid'],111111)
            panel.highlight_contributors({(222222,20)}); pump()
            self.assertIs(panel.selection.get_selected_item(),selected)
            self.assertTrue(any(item.get_child().has_css_class('syobs-chart-match') for item in panel.bound_cells.values()))
            panel.highlight_contributors({(222222,21)}); pump()
            self.assertFalse(any(item.get_child().has_css_class('syobs-chart-match') for item in panel.bound_cells.values()))
            cell=next(item for item in panel.bound_cells.values() if item.get_item() is selected)
            panel.show_context(cell,5,5); pump()
            menu=panel.context_menu
            self.assertIsInstance(menu,Gtk.PopoverMenu)
            self.assertEqual(menu_labels(menu),[['View details','Pin to top'],['Pause','Kill']])
            panel.raw=processes.metrics({111111:task(111111,1),222222:task(222222,50)},old,1,cpus=4); panel.populate(); pump()
            self.assertIs(panel.selection.get_selected_item(),selected)
            self.assertIs(panel.context_menu,menu)
            self.assertTrue(menu.activate_action('task.details',None)); pump()
            self.assertTrue(panel.expander.get_expanded())
            self.assertIn('PIDs: 111111',panel.details.get_text())
            panel.data_fresh=False; panel.selected_changed()
            self.assertFalse(panel.end.get_sensitive())
            with patch.object(processes,'terminate') as stop:
                panel.confirm(False); stop.assert_not_called()
            panel.data_fresh=True; panel.selected_changed()
            with patch.object(processes,'terminate') as stop:
                panel.confirm(False); pump()
                windows=Gtk.Window.get_toplevels()
                dialog=next(windows.get_item(i) for i in range(windows.get_n_items()) if isinstance(windows.get_item(i),Gtk.MessageDialog))
                dialog.response(Gtk.ResponseType.CANCEL); pump(); stop.assert_not_called()
            # A root-owned managed VM uses Docker controls, never raw PID
            # signaling. Opening/cancelling force confirmation has no effect.
            panel.vm_panel=VmPanel(window)
            selected.payload={**selected.payload,'vm':{'id':'a'*64,'name':'omarchy-windows','label':'Windows VM','manager':'docker','error':None,'started':'boot'},'uid':0}
            panel.selected_changed()
            self.assertEqual(panel.end.get_label(),'Shut down VM…')
            self.assertTrue(panel.end.get_sensitive())
            with patch.object(vms,'stop') as stop,patch.object(processes,'terminate') as signal_task:
                panel.confirm(True); pump()
                windows=Gtk.Window.get_toplevels()
                dialog=next(windows.get_item(i) for i in range(windows.get_n_items()) if isinstance(windows.get_item(i),Gtk.MessageDialog) and windows.get_item(i).get_visible())
                button=dialog.get_widget_for_response(Gtk.ResponseType.OK)
                self.assertFalse(button.get_sensitive())
                entry=dialog.get_content_area().get_last_child()
                self.assertIsInstance(entry,Gtk.Entry)
                entry.set_text('wrong'); self.assertFalse(button.get_sensitive())
                entry.set_text('omarchy-windows'); self.assertTrue(button.get_sensitive())
                dialog.response(Gtk.ResponseType.CANCEL); pump()
                stop.assert_not_called(); signal_task.assert_not_called()
            panel.search.set_text('222222'); panel.refilter(); pump()
            self.assertEqual(panel.filtered.get_n_items(),1)
            self.assertEqual(panel.filtered.get_item(0).payload['pid'],222222)
            self.assertIsNone(panel.selection.get_selected_item())
            self.assertFalse(panel.end.get_sensitive())
        finally: panel.closed=True; window.close(); pump()

    def test_select_window_pid_uses_exact_member_and_reveals_filtered_row(self):
        application=Gtk.Application(application_id='org.vcsoc.syobswindowtest'); application.register(None)
        window=Window(application,'SyObs window picker test'); panel=ProcessPanel(window); window.set_child(panel); window.present()
        context=GLib.MainContext.default()
        def pump():
            while context.pending(): context.iteration(False)
        def task(pid):
            return dict(pid=pid,ppid=1,start=20,uid=os.getuid(),user='test',name=f'Task {pid}',label=f'Task {pid}',exe=f'/test/{pid}',command=f'/test/{pid}',ticks=0,memory=1024,io=(0,0),threads=1,state='S')
        try:
            raw={111111:task(111111),222222:task(222222)}
            panel.raw=processes.metrics(raw,{},0,cpus=4); panel.populate(); pump()
            panel.search.set_text('111111'); pump()
            self.assertTrue(panel.select_window_pid(222222)); pump()
            self.assertEqual(panel.pinned_model.get_n_items(),1)
            self.assertEqual(panel.selection.get_n_items(),2)  # pin is a shortcut; keep the tree intact
            panel.search.set_text('111111'); panel.refilter(); pump()
            self.assertEqual(panel.pinned_model.get_n_items(),1)
            panel.search.set_text(''); panel.refilter(); pump()
            self.assertEqual(panel.selected_row().payload['pid'],222222)
            self.assertEqual(panel.search.get_text(),'')
            self.assertFalse(panel.select_window_pid(333333))
            self.assertEqual(panel.selected_row().payload['pid'],222222)
        finally: panel.closed=True; window.close(); pump()

    def test_default_tree_keeps_ancestry_through_sort_search_pin_and_updates(self):
        application=Gtk.Application(application_id='org.vcsoc.syobstreetest'); application.register(None)
        window=Window(application,'SyObs tree test'); panel=ProcessPanel(window); window.set_child(panel); window.present()
        context=GLib.MainContext.default()
        def pump():
            while context.pending(): context.iteration(False)
        def task(pid,ppid,uid=os.getuid()):
            return dict(pid=pid,ppid=ppid,start=20,uid=uid,user='test',name=f'Task {pid}',label=f'Task {pid}',exe=f'/test/{pid}',command=f'/test/{pid}',ticks=0,memory=1024,io=(0,0),threads=1,state='S')
        raw={task['pid']:task for task in (task(10,1,os.getuid()+1),task(11,10),task(12,10),task(13,11),task(20,1))}
        def populate():
            panel.raw=processes.metrics(raw,{},0); panel.populate(); pump()
        def pids():
            return [panel.selection.get_item(i).payload['pid'] for i in range(panel.selection.get_n_items())]
        try:
            populate()
            self.assertEqual(panel.mode.get_selected(),TREE)
            self.assertEqual(pids(),[10,11,13,12,20])
            row=panel.selection.get_item(2)
            item=next(item for item in panel.bound_cells.values()
                      if item.get_item() is row and isinstance(item.get_child(),Gtk.Box))
            self.assertTrue(item.get_child().get_first_child().get_visible())
            self.assertEqual(item.get_child().get_first_child().get_text(),row.branch)
            panel.selection.set_selected(2)
            self.assertEqual([m['pid'] for m in panel.selected_row().payload['members']],[13])
            panel.sort('pid'); pump()
            self.assertEqual(pids(),[20,10,12,11,13])
            self.assertIs(panel.selected_row(),row)
            panel.search.set_text('Task 13'); panel.refilter(); pump()
            self.assertEqual(pids(),[10,11,13])
            self.assertIs(panel.selected_row(),row)
            panel.mine.set_active(True); pump()
            self.assertEqual(pids(),[11,13])
            panel.search.set_text(''); panel.refilter(); panel.mine.set_active(False); pump()
            panel.set_pinned(row,True); pump()
            self.assertEqual(pids(),[20,10,12,11,13])
            self.assertIs(panel.pinned_selection.get_selected_item(),row)
            panel.set_pinned(row,False); pump()
            raw[13]['ppid']=20; populate()
            self.assertEqual(pids(),[20,13,10,12,11])
            self.assertIs(panel.selected_row(),row)
            raw[13]['start']+=1; populate()
            self.assertIsNone(panel.selected_row())
            panel.mode.set_selected(GROUPED); pump()
            self.assertEqual(pids(),[20,13,12,11,10])
            panel.mode.set_selected(FLAT); pump()
            self.assertEqual(pids(),[20,13,12,11,10])
            panel.mode.set_selected(TREE); pump()
            self.assertEqual(pids(),[20,13,10,12,11])
        finally: panel.closed=True; window.close(); pump()

    def test_branch_buttons_keep_nested_state_and_reveal_search_results(self):
        application=Gtk.Application(application_id='org.vcsoc.syobsbranchtest'); application.register(None)
        window=Window(application,'SyObs branch test'); panel=ProcessPanel(window); window.set_child(panel); window.present()
        context=GLib.MainContext.default()
        def pump():
            while context.pending(): context.iteration(False)
        raw={pid:dict(pid=pid,ppid=ppid,start=20,uid=os.getuid(),user='test',name=f'Task {pid}',label=f'Task {pid}',exe=f'/test/{pid}',command=f'/test/{pid}',ticks=0,memory=1024,io=(0,0),threads=1,state='S')
             for pid,ppid in ((10,1),(11,10),(12,11),(20,1))}
        def populate():
            panel.raw=processes.metrics(raw,{},0); panel.populate(); pump()
        def pids():
            return [row.payload['pid'] for row in panel.tree_store]
        def button(pid):
            item=next(item for item in panel.bound_cells.values() if isinstance(item.get_child(),Gtk.Box)
                      and item.get_item().payload['pid']==pid)
            return item.get_child().get_first_child().get_next_sibling().get_first_child()
        def click(pid,action):
            toggle=button(pid)
            self.assertTrue(toggle.get_visible())
            self.assertEqual(toggle.get_tooltip_text(),action+' branch')
            toggle.emit('clicked'); pump()
        try:
            populate()
            self.assertEqual(pids(),[10,11,12,20])
            self.assertFalse(button(12).get_visible())
            panel.selection.set_selected(2)
            click(11,'Collapse'); self.assertEqual(pids(),[10,11,20])
            self.assertIsNone(panel.selected_row())
            self.assertFalse(panel.end.get_sensitive())
            click(10,'Collapse'); self.assertEqual(pids(),[10,20])
            populate(); self.assertEqual(pids(),[10,20])
            panel.sort('pid'); pump(); self.assertEqual(pids(),[20,10])
            panel.mode.set_selected(FLAT); pump()
            self.assertFalse(button(10).get_visible())
            panel.mode.set_selected(TREE); pump()
            self.assertEqual(pids(),[20,10])
            click(10,'Expand'); self.assertEqual(pids(),[20,10,11])
            panel.search.set_text('Task 12'); panel.refilter(); pump()
            self.assertEqual(pids(),[10,11,12])
            click(10,'Collapse'); self.assertEqual(pids(),[10])
            panel.search.set_text(''); panel.refilter(); pump()
            self.assertEqual(pids(),[20,10,11])
            click(11,'Expand'); self.assertEqual(pids(),[20,10,11,12])
            click(11,'Collapse')
            raw[11]['start']=21; raw[12]['start']=22; populate()
            self.assertEqual(pids(),[20,10,11,12])
            self.assertEqual(button(11).get_tooltip_text(),'Collapse branch')
            bulk=panel.bulk_toggle
            self.assertEqual(bulk.get_tooltip_text(),'Collapse all branches')
            bulk.emit('clicked'); pump()
            self.assertEqual(pids(),[20,10])
            self.assertEqual(bulk.get_tooltip_text(),'Expand all branches')
            panel.view.emit('activate',1); pump()
            self.assertEqual(pids(),[20,10,11])  # nested branch was collapsed too
            bulk.emit('clicked'); pump(); bulk.emit('clicked'); pump()
            self.assertEqual(pids(),[20,10,11,12])
            panel.view.emit('activate',3); pump()
            self.assertEqual(pids(),[20,10,11,12])  # leaf activation is a no-op
            for label,expected in [('Collapse branch',[20,10,11]),('Expand branch',[20,10,11,12])]:
                # Open from a metric cell, not just the task name.
                item=next(item for item in panel.bound_cells.values() if isinstance(item.get_child(),Gtk.Label)
                          and item.get_item().payload['pid']==11)
                panel.show_context(item,5,5); pump()
                menu=panel.context_menu
                self.assertEqual(menu_labels(menu)[0],['View details',label,'Pin to top'])
                self.assertTrue(menu.activate_action('task.branch',None)); pump()
                self.assertEqual(pids(),expected)
            panel.mode.set_selected(FLAT); pump()
            self.assertFalse(bulk.get_visible())
        finally: panel.closed=True; window.close(); pump()

    def test_dashboard_navigation_and_shared_charts(self):
        from app import build
        application=Gtk.Application(application_id='org.vcsoc.syobsdashboardtest'); application.register(None)
        window=Window(application,'Dashboard test'); build(window); window.present()
        context=GLib.MainContext.default()
        def pump():
            deadline=time.monotonic()+.2
            while time.monotonic()<deadline:
                while context.pending(): context.iteration(False)
                time.sleep(.005)
        pump()
        try:
            self.assertEqual(window.pages.get_visible_child_name(),'dashboard')
            dashboard=window.pages.get_visible_child()
            self.assertIs(dashboard.get_start_child(),window.process_panel)
            rail=window.box.get_first_child(); toggle=rail.get_first_child()
            self.assertEqual(toggle.get_tooltip_text(),'Expand navigation')
            toggle.emit('clicked')
            self.assertEqual(toggle.get_tooltip_text(),'Collapse navigation')
            toggle.emit('clicked')
            for page in ('tasks','performance','graphics','dashboard'):
                window.pages.set_visible_child_name(page)
                self.assertEqual(window.pages.get_visible_child_name(),page)
            self.assertIs(dashboard.get_start_child(),window.process_panel)
            self.assertIsNotNone(window.chart_widgets['cpu'].get_parent())
        finally:
            window.close(); pump()

    def test_dashboard_split_survives_navigation_and_restart(self):
        import tempfile
        from app import build
        application=Gtk.Application(application_id='org.vcsoc.syobssplittest'); application.register(None)
        context=GLib.MainContext.default()
        def pump():
            deadline=time.monotonic()+.3
            while time.monotonic()<deadline:
                while context.pending(): context.iteration(False)
                time.sleep(.005)
        with tempfile.TemporaryDirectory() as directory, patch('dashboard.state_dir',return_value=Path(directory)):
            window=Window(application,'Split test'); build(window); window.present(); pump()
            paned=window.pages.get_visible_child()
            self.assertAlmostEqual(paned.get_position()/paned.get_width(),.6,delta=.05)
            paned.set_position(round(paned.get_width()*.7)); pump()
            window.pages.set_visible_child_name('tasks'); pump()
            window.pages.set_visible_child_name('dashboard'); pump()
            self.assertAlmostEqual(paned.get_position()/paned.get_width(),.7,delta=.05)
            window.close(); pump()
            window=Window(application,'Split test restart'); build(window); window.present(); pump()
            paned=window.pages.get_visible_child()
            self.assertAlmostEqual(paned.get_position()/paned.get_width(),.7,delta=.05)
            window.close(); pump()

    def test_target_button_picks_hyprland_window_without_process_action(self):
        from app import build
        import window_picker
        application=Gtk.Application(application_id='org.vcsoc.syobspickertest'); application.register(None)
        window=Window(application,'Window target button test'); build(window); window.present()
        context=GLib.MainContext.default()
        def pump():
            deadline=time.monotonic()+.5
            while time.monotonic()<deadline:
                while context.pending(): context.iteration(False)
                time.sleep(.005)
        try:
            window.sampler.close()
            task=dict(pid=222222,ppid=1,start=20,uid=os.getuid(),user='test',name='Target',label='Target',exe='/test/target',command='target',ticks=0,memory=1024,io=(0,0),threads=1,state='S')
            panel=window.process_panel
            panel.raw=processes.metrics({222222:task},{},0); panel.populate(); pump()
            target=window.toolbar.get_last_child().get_prev_sibling()
            self.assertIn('Hold this icon',target.get_tooltip_text())
            client={'pid':222222,'address':'0x222','class':'test','title':'Target'}
            controllers=target.observe_controllers()
            gesture=next(controllers.get_item(i) for i in range(controllers.get_n_items())
                         if isinstance(controllers.get_item(i),Gtk.GestureClick))
            with patch.object(window_picker,'DragWatcher') as Watcher,patch.object(processes,'terminate') as stop:
                gesture.emit('pressed',1,2.0,2.0); pump()
                self.assertIsNone(panel.selection.get_selected_item())  # motion alone cannot select
                self.assertTrue(target.has_css_class('suggested-action'))
                self.assertIsNotNone(target.get_cursor())
                self.assertIsNotNone(window.get_cursor())
                Watcher.call_args.args[0](client)  # explicit compositor release notification
                pump()
                self.assertEqual(panel.selected_row().payload['pid'],222222)
                self.assertFalse(target.has_css_class('suggested-action'))
                self.assertIsNone(target.get_cursor())
                self.assertIsNone(window.get_cursor())
                Watcher.return_value.stop.assert_called_once()
                # GTK may retain the Wayland pointer grab and deliver release
                # locally; that route must target by compositor cursor too.
                panel.pinned_selection.set_selected(Gtk.INVALID_LIST_POSITION)
                with patch.object(window_picker,'window_at_pointer',return_value=client):
                    gesture.emit('pressed',1,2.0,2.0); pump()
                    self.assertIsNone(panel.selection.get_selected_item())
                    gesture.emit('released',1,80.0,80.0); pump()
                    self.assertEqual(panel.selected_row().payload['pid'],222222)
                stop.assert_not_called()
        finally: window.close(); pump()

    def test_initial_cpu_warmup_keeps_view_at_top(self):
        application=Gtk.Application(application_id='org.vcsoc.syobsscrolltest'); application.register(None)
        window=Window(application,'SyObs scroll test'); panel=ProcessPanel(window); window.set_child(panel); window.set_default_size(1000,400); window.present()
        context=GLib.MainContext.default()
        def pump():
            deadline=time.monotonic()+.3
            while time.monotonic()<deadline:
                while context.pending(): context.iteration(False)
                time.sleep(.005)
        raw={pid:dict(pid=pid,ppid=1,start=20,uid=os.getuid(),user='test',name=f'Task {pid}',label=f'Task {pid}',exe=f'/test/{pid}',command=f'/test/{pid}',ticks=0,memory=1024,io=(0,0),threads=1,state='S') for pid in range(10000,10100)}
        try:
            panel.raw=processes.metrics(raw,{},0,cpus=4); panel.populate(); pump()
            busy={pid:{**item,'ticks':pid-10000} for pid,item in raw.items()}
            panel.raw=processes.metrics(busy,raw,1,cpus=4); panel.populate(); pump()
            self.assertEqual(panel.selection.get_item(0).payload['pid'],10099)
            self.assertLessEqual(panel.scroller.get_vadjustment().get_value(),1)
            self.assertIsNone(panel.selection.get_selected_item())
        finally: panel.closed=True; window.close(); pump()
