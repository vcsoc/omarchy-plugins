"""Regression coverage for Hyprland 0.56.2: unknown float actions toggle.

No subprocess in these unit tests may reach the user's compositor.
"""
import argparse
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import paneweave as p


class ModeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.patches = [
            patch.multiple(p, STATE_DIR=base, SETTINGS=base/'settings.json', WORKSPACE_LAYOUTS=base/'layouts'),
            patch.object(p.subprocess, 'run', side_effect=AssertionError('Unit test attempted live IPC')),
            patch.object(p, 'hypr_json', side_effect=self.query),
            patch.object(p, 'eval_lua', side_effect=self.evaluate),
        ]
        for item in self.patches: item.start(); self.addCleanup(item.stop)
        self.monitors = [{'name':'A','focused':True,'width':1200,'height':800,'scale':1,'activeWorkspace':{'id':1}}]
        self.workspaces = [{'id':1,'monitor':'A','tiledLayout':'scrolling'}]
        self.windows = [{'address':'0x1','workspace':{'id':1},'floating':False,'at':[0,0]}, {'address':'0x2','workspace':{'id':1},'floating':True,'at':[600,0]}]
        self.code = []

    def query(self, command):
        return {'monitors':self.monitors, 'workspaces':self.workspaces, 'clients':self.windows, 'activeworkspace':{'id':1}, 'activewindow':self.windows[0]}[command]

    def evaluate(self, code):
        self.code.append(code)
        layout = re.search(r'layout = "(\w+)"', code)
        if layout: self.workspaces[0]['tiledLayout'] = layout[1]
        for action, address in re.findall(r'action="(\w+)",window="address:(0x\w+)"', code):
            window = next(w for w in self.windows if w['address'] == address)
            # Mirror the installed compositor, including its dangerous default.
            window['floating'] = True if action in ('enable','on') else False if action in ('disable','off') else not window['floating']

    def apply(self, command):
        return p.apply_scoped(argparse.Namespace(command=command, monitor='A', workspace=1))

    def test_repeated_dwindle_selects_layout_and_never_toggles(self):
        for _ in range(4):
            result = self.apply('tile')
            self.assertTrue(result['ok'], result)
            self.assertEqual(self.workspaces[0]['tiledLayout'], 'dwindle')
            self.assertFalse(any(w['floating'] for w in self.windows))
        self.assertEqual(sum('workspace_rule' in code for code in self.code), 1)
        self.assertIn('"dwindle"', (p.WORKSPACE_LAYOUTS/'1.lua').read_text())

    def test_repeated_free_never_retiles(self):
        for _ in range(4):
            self.assertTrue(self.apply('float-all')['ok'])
            self.assertTrue(all(w['floating'] for w in self.windows))
        self.assertEqual(self.workspaces[0]['tiledLayout'], 'scrolling')

    def test_scrolling_then_dwindle_are_explicit(self):
        self.apply('tile')
        for _ in range(2):
            self.assertTrue(self.apply('scrolling')['ok'])
            self.assertEqual(self.workspaces[0]['tiledLayout'], 'scrolling')
            self.assertFalse(any(w['floating'] for w in self.windows))
        self.assertTrue(self.apply('tile')['ok'])
        self.assertEqual(self.workspaces[0]['tiledLayout'], 'dwindle')

    def test_status_uses_compositor_not_remembered_label(self):
        for w in self.windows: w['floating'] = False
        p.record_mode('dwindle', 'Dwindle tiling', 1)
        self.assertEqual(p.status()['monitors'][0]['mode'], 'scrolling')
        self.workspaces[0]['tiledLayout'] = 'master'
        self.assertEqual(p.status()['monitors'][0]['modeLabel'], 'Master tiling')

    def test_refused_mode_is_not_reported_or_saved_as_success(self):
        with patch.object(p, 'eval_lua'), patch.object(p.time, 'sleep'):
            result = self.apply('tile')
        self.assertFalse(result['ok'])
        self.assertIn('did not confirm', result['error'])
        self.assertFalse((p.WORKSPACE_LAYOUTS/'1.lua').exists())

    def test_legacy_actions_rejected(self):
        for action in ('set','unset','toggle'):
            with self.assertRaises(ValueError): p.set_monitor_workspace_floating(action, 'A')
            with self.assertRaises(ValueError): p.set_workspace_floating(action)

    def test_placement_uses_supported_enable_action(self):
        code = ';'.join(p.placement_expressions(self.windows[0], (0,0,500,700)))
        self.assertIn('action="enable"', code)

    def test_single_window_dispatch_uses_supported_actions(self):
        with patch.object(p.subprocess, 'run') as run:
            run.return_value.returncode = 0
            p.dispatch('setfloating', 'address:0x1')
            self.assertIn('action="enable"', run.call_args.args[0][-1])
            p.dispatch('settiled', 'address:0x1')
            self.assertIn('action="disable"', run.call_args.args[0][-1])

    def test_navigation_targets_selected_workspace(self):
        for w in self.windows: w['floating'] = False
        with patch.object(p, 'dispatch') as dispatch:
            p.scroll_focus('right', 'A')
            dispatch.assert_called_once_with('focuswindow', 'address:0x2')


if __name__ == '__main__': unittest.main()
