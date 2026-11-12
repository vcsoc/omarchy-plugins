import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app

class AudioTests(unittest.TestCase):
    def test_audio_snapshot_uses_structured_output(self):
        with patch.object(app,'run',side_effect=['[{"index":2,"name":"speaker"}]','[{"index":9,"sink":2}]']) as run:
            sinks,streams=app.snapshot()
        self.assertEqual(sinks[0]['index'],2)
        self.assertEqual(streams[0]['sink'],2)
        self.assertEqual(run.call_args_list[0].args,('pactl','-f','json','list','sinks'))
        self.assertEqual(run.call_args_list[1].args,('pactl','-f','json','list','sink-inputs'))
