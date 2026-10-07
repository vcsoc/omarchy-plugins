import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app

class MetricsTests(unittest.TestCase):
    @unittest.skipUnless(Path('/proc/stat').exists(),'Linux procfs required')
    def test_read_only_sample(self):
        value=app.sample()
        self.assertEqual(len(value['cpu']),8)
        self.assertGreater(value['memory']['MemTotal'],0)
        self.assertIsInstance(value['network'],dict)
        self.assertTrue(all(rx>=0 and tx>=0 for rx,tx in value['network'].values()))
