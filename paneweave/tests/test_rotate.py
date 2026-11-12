import unittest
import shutil
import subprocess
from unittest.mock import patch
from test_paneweave import paneweave


class RotateTests(unittest.TestCase):
    def test_tiled_rotation_uses_swaps_not_float(self):
        windows = [{"address": hex(i + 1), "floating": False,
                    "at": [i * 300, 0], "size": [300, 600]} for i in range(3)]
        with patch.object(paneweave, "workspace_windows", return_value=windows) as query, \
             patch.object(paneweave, "dispatch_many") as send:
            paneweave.rotate_placements("DP-1")
        query.assert_called_once_with("DP-1")
        self.assertEqual(send.call_args.kwargs, {"preserve_cursor": True})
        expressions = send.call_args.args[0]
        self.assertEqual(len(expressions), 2)
        self.assertTrue(all("window.swap" in value for value in expressions))
        self.assertIn('window="address:0x1",target="address:0x2"', expressions[0])
        self.assertIn('window="address:0x2",target="address:0x3"', expressions[1])

    def test_floating_rotation_never_changes_mode(self):
        windows = [{"address": hex(i + 1), "floating": True,
                    "at": [i * 300, 0], "size": [300, 600]} for i in range(2)]
        with patch.object(paneweave, "workspace_windows", return_value=windows), \
             patch.object(paneweave, "dispatch_many") as send:
            paneweave.rotate_placements()
        expressions = send.call_args.args[0]
        self.assertEqual(send.call_args.kwargs, {"preserve_cursor": True})
        self.assertEqual(len(expressions), 4)
        self.assertFalse(any("window.float(" in value or "window.swap" in value for value in expressions))

    @unittest.skipUnless(shutil.which("lua"), "Lua interpreter required")
    def test_cursor_guard_restores_setting_on_success_and_errors(self):
        for previous in ("true", "false"):
            for behavior in ('return {ok=true}', 'return {ok=false,error="refused"}', 'error("failure")'):
                with self.subTest(previous=previous, behavior=behavior):
                    with patch.object(paneweave, "eval_lua") as evaluate:
                        paneweave.dispatch_many(["{}"], preserve_cursor=True)
                    code = evaluate.call_args.args[0]
                    stub = ('local setting=' + previous + '; local calls=0; '
                            'hl={get_config=function() return setting end, '
                            'config=function(c) setting=c.cursor.no_warps; calls=calls+1 end, '
                            'dispatch=function() assert(setting==true); ' + behavior + ' end}; '
                            'local ok=pcall(function() ' + code + ' end); '
                            'assert(setting==' + previous + '); assert(calls==2); '
                            'assert(ok==' + ('true' if behavior=='return {ok=true}' else 'false') + ')')
                    result = subprocess.run(['lua', '-'], input=stub, text=True, capture_output=True)
                    self.assertEqual(result.returncode, 0, result.stderr)

    def test_empty_rotation_does_not_touch_compositor(self):
        with patch.object(paneweave, "eval_lua") as evaluate:
            paneweave.dispatch_many([], preserve_cursor=True)
        evaluate.assert_not_called()
