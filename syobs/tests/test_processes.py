import os
import sys
import signal
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import processes as p


def process(pid=120,ppid=1,exe='/usr/bin/chromium',start=10,ticks=0,uid=None):
    return dict(pid=pid,ppid=ppid,exe=exe,start=start,ticks=ticks,uid=os.getuid() if uid is None else uid,
                name='chromium',label='Chromium',state='S',threads=1,memory=1024,io=(0,0),user='test',command='chromium')


class ProcessTests(unittest.TestCase):
    def test_stat_handles_spaces_and_closing_parentheses(self):
        fields=['0']*22; fields[0]='S'; fields[1]='1'; fields[11]='10'; fields[12]='5'; fields[17]='3'; fields[19]='1234'; fields[21]='7'
        item=p.parse_stat('42 (odd ) process) '+' '.join(fields))
        self.assertEqual(item['name'],'odd ) process'); self.assertEqual(item['ticks'],15)
        self.assertEqual(item['start'],1234); self.assertEqual(item['threads'],3)
    def test_cpu_is_percentage_of_entire_machine(self):
        old=process(); current=process(ticks=os.sysconf('SC_CLK_TCK'))
        row=p.metrics({120:current},{120:old},1,cpus=4)[0]
        self.assertEqual(row['cpu'],25); self.assertEqual(row['core_cpu'],100)
    def test_reused_pid_never_inherits_rates(self):
        row=p.metrics({120:process(start=11,ticks=999)},{120:process()},1)[0]
        self.assertIsNone(row['cpu']); self.assertIsNone(row['read'])
    def test_missing_io_is_not_zero(self):
        current=process(); current['io']=None
        row=p.metrics({120:current},{120:process()},1)[0]
        self.assertIsNone(row['read']); self.assertIsNone(row['write'])
    def test_tree_links_different_executables_and_keeps_search_ancestors(self):
        rows=[process(14,10),process(13,12),process(10),process(12,10,exe='/usr/bin/python'),process(20,99)]
        order=lambda siblings:sorted(siblings,key=lambda row:row['pid'])
        def tree(matches):
            return [(row['pid'],branch) for row,branch,_ in p.process_tree(rows,order,matches)]
        self.assertEqual(tree(lambda _:True),[(10,''),(12,'\u251c\u2500'),(13,'\u2502 \u2514\u2500'),(14,'\u2514\u2500'),(20,'')])
        self.assertEqual(tree(lambda row:row['pid']==13),[(10,''),(12,'\u2514\u2500'),(13,'  \u2514\u2500')])
    def test_collapsed_tree_keeps_parent_and_skips_all_descendants(self):
        rows=[process(10),process(11,10),process(12,11),process(20)]
        def tree(collapsed):
            return [(row['pid'],has_children) for row,_,has_children in
                    p.process_tree(rows,lambda siblings:siblings,lambda _:True,collapsed)]
        self.assertEqual(tree({(10,10),(11,10)}),[(10,True),(20,False)])
        self.assertEqual(tree({(11,10)}),[(10,True),(11,True),(20,False)])
        self.assertEqual(tree({(10,9)}),[(10,True),(11,True),(12,False),(20,False)])
    def test_tree_keeps_roots_for_reused_pids_and_breaks_cycles(self):
        rows=[process(10,11),process(11,10),process(12,20),process(20,start=30),process(30,30)]
        tree=list(p.process_tree(rows,lambda siblings:siblings,lambda _:True))
        self.assertEqual([row['pid'] for row,_,_ in tree],[10,11,12,20,30])
        self.assertEqual([row['pid'] for row,branch,_ in tree if not branch],[10,12,20,30])
    def test_groups_related_children_but_not_other_browser_instances(self):
        raw={n['pid']:n for n in (process(),process(121,120),process(122,121),process(200))}
        groups=p.group_applications(p.metrics(raw,raw,1))
        self.assertEqual(sorted(g['count'] for g in groups),[1,3])
        self.assertEqual(next(g for g in groups if g['pid']==120)['memory'],3072)
    def test_new_child_does_not_hide_busy_browser(self):
        old={120:process()}; raw={120:process(ticks=os.sysconf('SC_CLK_TCK')),121:process(121,120)}
        group=p.group_applications(p.metrics(raw,old,1,cpus=4))[0]
        self.assertEqual(group['cpu'],25); self.assertIn('cpu',group['partial'])
    def test_self_and_other_users_are_read_only(self):
        self.assertFalse(p.can_terminate([process(pid=os.getpid())]))
        self.assertFalse(p.can_terminate([process(pid=1)]))
        self.assertFalse(p.can_terminate([process(uid=os.getuid()+1)]))
    def test_no_signal_when_identity_changed(self):
        with patch.object(p.os,'pidfd_open',return_value=99),patch.object(p.os,'close') as close,patch.object(p,'read_process',return_value=process(start=11)),patch.object(p.signal,'pidfd_send_signal') as send:
            with self.assertRaises(ProcessLookupError): p.terminate([process()])
            send.assert_not_called(); close.assert_called_once_with(99)
    def test_all_identities_checked_before_any_signal(self):
        with patch.object(p.os,'pidfd_open',side_effect=[98,99]),patch.object(p.os,'close'),patch.object(p,'read_process',side_effect=[process(),process(121,start=99)]),patch.object(p.signal,'pidfd_send_signal') as send:
            with self.assertRaises(ProcessLookupError): p.terminate([process(),process(121)])
            send.assert_not_called()
    def test_force_and_normal_signals_are_distinct(self):
        for force,expected in [(False,signal.SIGTERM),(True,signal.SIGKILL)]:
            with patch.object(p.os,'pidfd_open',return_value=99),patch.object(p.os,'close'),patch.object(p,'read_process',return_value=process()),patch.object(p.signal,'pidfd_send_signal') as send:
                p.terminate([process()],force); send.assert_called_once_with(99,expected)
    def test_real_owned_test_child_can_be_terminated(self):
        # This test creates and stops ONLY its own disposable child.
        child=subprocess.Popen([sys.executable,'-c','import time; time.sleep(30)'])
        try:
            target=p.read_process(child.pid)
            report=p.terminate([target]); self.assertIn('sent to 1',report)
            self.assertEqual(child.wait(timeout=3),-signal.SIGTERM)
        finally:
            if child.poll() is None: child.kill(); child.wait()
    def test_headless_gpu_process_is_identifiable(self):
        self.assertEqual(p.friendly_name('chromium',['/usr/lib/chromium/chromium','--type=gpu-process','--headless']),'Chromium · GPU (headless)')

if __name__=='__main__': unittest.main()
