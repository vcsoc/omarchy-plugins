import sys,json,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app

class AtlasTests(unittest.TestCase):
    def test_selector_string_is_quoted(self):
        value='name"; malicious() --'
        self.assertEqual(json.loads(app.lua_string(value)),value)
    def test_snapshot_is_read_only(self):
        with patch.object(app,'run',return_value='[]') as run:
            self.assertEqual(app.snapshot(),[[],[],[]])
        self.assertEqual([x.args for x in run.call_args_list],[('hyprctl','-j',kind) for kind in ('monitors','workspaces','clients')])
