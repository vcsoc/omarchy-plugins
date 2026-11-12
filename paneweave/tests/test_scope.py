import argparse
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import paneweave as p


class ScopeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.ipc=patch.object(p,'eval_lua'); self.ipc.start(); self.addCleanup(self.ipc.stop)
        self.state=patch.multiple(p,STATE_DIR=Path(self.tmp.name),SETTINGS=Path(self.tmp.name)/'settings.json',WORKSPACE_LAYOUTS=Path(self.tmp.name)/'layouts'); self.state.start(); self.addCleanup(self.state.stop)
        self.monitors=[{'name':'A','focused':True,'x':0,'y':0,'width':1000,'height':800,'scale':1,'activeWorkspace':{'id':1}}, {'name':'B','focused':False,'x':1000,'y':0,'width':1200,'height':900,'scale':1,'activeWorkspace':{'id':3}}]
        self.workspaces=[{'id':1,'monitor':'A'},{'id':2,'monitor':'A'},{'id':3,'monitor':'B'},{'id':-99,'monitor':'A'}]
        self.clients=[{'address':str(i),'workspace':{'id':i},'mapped':True,'floating':True} for i in (1,2,3,-99)]
        self.hypr=patch.object(p,'hypr_json',side_effect=lambda command:{'monitors':self.monitors,'workspaces':self.workspaces,'clients':self.clients,'activeworkspace':{'id':1}}[command]); self.hypr.start(); self.addCleanup(self.hypr.stop)
    def args(self,command='spacing',monitor='A',**kw):
        return argparse.Namespace(command=command,monitor=monitor,gap=kw.get('gap',12),edge_margin=6,rows=2,columns=2,workspace=kw.get('workspace'))
    def test_default_scope_is_local_and_spacing_does_not_leak(self):
        p.apply_scoped(self.args())
        settings=p.load_base_settings()
        self.assertEqual(settings['changeScope'],'workspace')
        self.assertEqual(p.settings_for_workspace(settings,1)['gap'],12)
        self.assertEqual(p.settings_for_workspace(settings,2)['gap'],8)
    def test_all_includes_hidden_workspaces_on_other_monitors_not_special(self):
        p.set_scope('all')
        with patch.object(p,'place_many') as place:
            result=p.apply_scoped(self.args('grid'))
        self.assertEqual(result['workspaces'],3)
        self.assertEqual([call.args[0][0]['workspace']['id'] for call in place.call_args_list],[1,2,3])
        self.assertGreaterEqual(place.call_args_list[2].args[1][0][0],1000)
    def test_local_changes_only_selected_monitor_workspace(self):
        with patch.object(p,'place_many') as place:
            p.apply_scoped(self.args('grid','B'))
        self.assertEqual(place.call_count,1)
        self.assertEqual(place.call_args.args[0][0]['workspace']['id'],3)
    def test_mode_change_targets_inactive_workspaces_without_focus_switch(self):
        p.set_scope('all')
        with patch.object(p,'dispatch_many') as dispatch, patch.object(p,'verify_mode'):
            result=p.apply_scoped(self.args('tile'))
        self.assertTrue(result['ok'])
        self.assertEqual(dispatch.call_count,3)
        self.assertIn('address:2',str(dispatch.call_args_list[1]))
        self.assertEqual(self.monitors[0]['activeWorkspace']['id'],1)
    def test_switching_scope_preserves_independent_preferences(self):
        p.apply_scoped(self.args(gap=17))
        p.set_scope('all'); p.apply_scoped(self.args(gap=3))
        self.assertEqual(p.settings_for_workspace(p.load_base_settings(),1)['gap'],3)
        p.set_scope('workspace')
        self.assertEqual(p.settings_for_workspace(p.load_base_settings(),1)['gap'],17)
        self.assertIsNone(p.TARGET.get())
    def test_local_grid_preferences_survive_global_grid_change(self):
        local=self.args('grid'); local.rows=3
        shared=self.args('grid'); shared.rows=5
        with patch.object(p,'place_many'):
            p.apply_scoped(local); p.set_scope('all'); p.apply_scoped(shared)
        p.set_scope('workspace')
        self.assertEqual(p.settings_for_workspace(p.load_base_settings(),1)['gridRows'],3)
    def test_ui_revision_changes_with_panel_content(self):
        panel=Path(self.tmp.name)/'Panel.qml'; panel.write_text('old panel')
        with patch.object(p,'__file__',str(Path(self.tmp.name)/'paneweave.py')):
            old=p.panel_revision(); panel.write_text('new settings panel')
            self.assertNotEqual(old,p.panel_revision())
    def test_scope_toggle_itself_never_dispatches(self):
        with patch.object(p,'dispatch_many') as dispatch:
            p.set_scope('all'); p.set_scope('workspace')
        dispatch.assert_not_called()
    def test_pinned_workspace_survives_focus_change(self):
        with patch.object(p,'place_many') as place:
            p.apply_scoped(self.args('grid',workspace=2))
        self.assertEqual(place.call_args.args[0][0]['workspace']['id'],2)
    def test_missing_pinned_workspace_fails_closed(self):
        with self.assertRaises(p.HyprError): p.apply_scoped(self.args(workspace=50))
    def test_status_exposes_each_workspaces_spacing(self):
        p.apply_scoped(self.args('spacing','B',gap=24))
        with patch.object(p,'load_snapshots',return_value={}): result=p.status()
        self.assertEqual([m['gap'] for m in result['monitors']],[8,24])
    def test_failures_report_partial_result_and_clear_context(self):
        p.set_scope('all')
        with patch.object(p,'place_many',side_effect=[None,p.HyprError('failed'),None]):
            result=p.apply_scoped(self.args('grid'))
        self.assertFalse(result['ok']); self.assertIn('Workspace 2',result['error']); self.assertIsNone(p.TARGET.get())

if __name__=='__main__': unittest.main()
