import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import gpu
import vms

ID='a'*64
VM={'manager':'docker','id':ID,'started':'boot-one','error':None}


class GpuTests(unittest.TestCase):
    def test_nvidia_units_and_unavailable_counters(self):
        item=gpu.parse_nvidia('00000000:01:00.0, NVIDIA RTX 2060, 17, 512, 6144, 48, 2.8, [N/A]')[0]
        self.assertEqual(item['id'],'0000:01:00.0')
        self.assertEqual(item['usage'],17)
        self.assertEqual(item['memory_used'],512*2**20)
        self.assertIsNone(item['fan'])
    def test_missing_utilization_does_not_become_zero(self):
        item=gpu.parse_nvidia('00000000:01:00.0, GPU, [Not Supported], 0, 100, N/A, N/A, N/A')[0]
        self.assertIsNone(item['usage']); self.assertIsNone(item['temperature'])
    def test_missing_sysfs_counter_is_unavailable(self):
        self.assertIsNone(gpu.read_number(Path('/definitely-no-gpu-counter')))


class VmTests(unittest.TestCase):
    def test_rejects_non_container_identity(self):
        with patch.object(vms,'command') as run:
            with self.assertRaises(ValueError): vms.inspect('omarchy-windows; echo bad')
            run.assert_not_called()
    def test_normal_stop_uses_exact_container_and_disclosed_timeout(self):
        with patch.object(vms,'inspect',side_effect=[{'state':{'Running':True,'StartedAt':'boot-one'}},{'state':{'Running':False}}]),patch.object(vms,'command') as run:
            report=vms.stop(VM)
            run.assert_called_once_with(['/usr/bin/docker','stop','--time=120',ID],timeout=150)
            self.assertIn('is stopped',report)
    def test_force_stop_does_not_remove_disks_or_container(self):
        with patch.object(vms,'inspect',side_effect=[{'state':{'Running':True,'StartedAt':'boot-one'}},{'state':{'Running':False}}]),patch.object(vms,'command') as run:
            vms.stop(VM,True)
            run.assert_called_once_with(['/usr/bin/docker','kill','--signal=KILL',ID],timeout=30)
    def test_restarted_vm_requires_new_confirmation(self):
        with patch.object(vms,'inspect',return_value={'state':{'Running':True,'StartedAt':'boot-two'}}),patch.object(vms,'command') as run:
            with self.assertRaises(ValueError): vms.stop(VM)
            run.assert_not_called()
    def test_already_stopped_vm_does_not_receive_an_action(self):
        with patch.object(vms,'inspect',return_value={'state':{'Running':False}}),patch.object(vms,'command') as run:
            self.assertIn('already stopped',vms.stop(VM)); run.assert_not_called()
    def test_inaccessible_manager_is_not_bypassed(self):
        with patch.object(vms,'command') as run:
            with self.assertRaises(ValueError): vms.stop({**VM,'error':'permission denied'})
            run.assert_not_called()

if __name__=='__main__': unittest.main()
