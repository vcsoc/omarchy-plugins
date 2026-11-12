import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import ui
import app

class PluginTests(unittest.TestCase):
    def test_manifest_entrypoints_exist(self):
        manifest=json.loads((ROOT/'manifest.json').read_text())
        for entry in manifest['entryPoints'].values(): self.assertTrue((ROOT/entry).is_file())
        self.assertTrue(callable(app.build))
    def test_private_state_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'state.json'
            ui.save(path,{'value':'special ; $ characters'})
            self.assertEqual(ui.load(path,{}),{'value':'special ; $ characters'})
            self.assertEqual(path.stat().st_mode & 0o777,0o600)
    def test_commands_use_argument_lists(self):
        with patch.object(ui.subprocess,'run') as call:
            call.return_value.returncode=0
            call.return_value.stdout='ok'
            ui.run('example','a; echo unsafe')
            self.assertEqual(call.call_args.args[0],['example','a; echo unsafe'])
            self.assertNotIn('shell',call.call_args.kwargs)
    def test_command_failure_is_reported(self):
        with patch.object(ui.subprocess,'run') as call:
            call.return_value.returncode=1
            call.return_value.stderr='Expected diagnostic'
            with self.assertRaisesRegex(RuntimeError,'Expected diagnostic'): ui.run('example')

if __name__=='__main__': unittest.main()
