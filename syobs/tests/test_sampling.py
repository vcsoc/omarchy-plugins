import sys
import queue
import threading
import time
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sampling import Sampler


class SamplingTests(unittest.TestCase):
    def make(self,system=None,gpu=None):
        self.now=0.; self.deliveries=queue.Queue(); self.samples=[]; self.health=[]
        self.sampler=Sampler(system or (lambda:{'time':self.now,'processes':{}}),gpu or (lambda:[]),lambda _:[],self.deliveries.put,lambda s,old:self.samples.append(s),self.health.append,clock=lambda:self.now)
        self.addCleanup(self.sampler.close)
        return self.sampler
    def pump(self,seconds=.06):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            try: self.deliveries.get(timeout=.005)()
            except queue.Empty: pass
    def test_slow_gpu_never_blocks_task_sampling(self):
        gate=threading.Event(); self.addCleanup(gate.set)
        sampler=self.make(gpu=lambda:(gate.wait(2),[])[1])
        for i in range(4): self.now=i; sampler.tick(); self.pump()
        self.assertEqual(len(self.samples),4)
        self.assertIn('gpu',sampler.busy)
        self.assertLessEqual(len(sampler.busy),3)
        gate.set(); self.pump()
    def test_repeated_refresh_does_not_spawn_overlapping_workers(self):
        gate=threading.Event(); self.addCleanup(gate.set); calls=[]
        def system(): calls.append(1); gate.wait(2); return {'processes':{}}
        sampler=self.make(system=system)
        for _ in range(100): sampler.refresh(); sampler.tick()
        self.pump(); self.assertEqual(len(calls),1)
        gate.set(); self.pump()
    def test_pause_discards_inflight_data_and_refresh_works_while_paused(self):
        gate=threading.Event(); self.addCleanup(gate.set)
        sampler=self.make(system=lambda:(gate.wait(2),{'processes':{}})[1])
        sampler.tick(); sampler.pause(True); gate.set(); self.pump()
        self.assertEqual(self.samples,[])
        sampler.refresh(); sampler.tick(); self.pump()
        self.assertEqual(len(self.samples),1)
        self.now=10; sampler.tick(); self.pump()
        self.assertEqual(len(self.samples),1)
    def test_close_prevents_late_ui_updates(self):
        gate=threading.Event(); self.addCleanup(gate.set)
        sampler=self.make(system=lambda:(gate.wait(2),{'processes':{}})[1])
        sampler.tick(); sampler.close(); gate.set(); self.pump()
        self.assertEqual(self.samples,[])
        self.assertFalse(sampler.tick())
    def test_failed_sample_preserves_last_data_and_recovers(self):
        fail=[False]
        def system():
            if fail[0]: raise OSError('test read failure')
            return {'processes':{}}
        sampler=self.make(system=system); sampler.tick(); self.pump()
        fail[0]=True; self.now=2; sampler.tick(); self.pump()
        self.assertEqual(len(self.samples),1); self.assertIn('system',sampler.errors)
        self.assertEqual(sampler.last['system'],0)
        fail[0]=False; self.now=4; sampler.tick(); self.pump()
        self.assertEqual(len(self.samples),2); self.assertNotIn('system',sampler.errors)

if __name__=='__main__': unittest.main()
