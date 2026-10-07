import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app


class RatesTests(unittest.TestCase):
    def test_cpu_includes_iowait_as_idle(self):
        self.assertEqual(app.cpu_percent([20,0,0,10,10,0,0,0],[0]*8),50)
    def test_cpu_first_or_reset_counter_is_missing(self):
        self.assertIsNone(app.cpu_percent([0]*8,[0]*8))
    def test_rates_use_real_elapsed_time(self):
        self.assertEqual(app.transfer_rates({'eth0':(500,300)},{'eth0':(100,100)},2),[200,100])
    def test_new_interfaces_and_counter_resets_do_not_spike(self):
        self.assertEqual(app.transfer_rates({'eth0':(50,10),'new':(999,999)},{'eth0':(100,100)},1),[0,0])
    def test_loopback_can_be_excluded(self):
        self.assertEqual(app.transfer_rates({'lo':(900,900)},{'lo':(0,0)},1,('lo',)),[0,0])
    def test_bytes_units(self):
        self.assertEqual(app.human_bytes(1024),'1.0 KiB')

if __name__=='__main__': unittest.main()
