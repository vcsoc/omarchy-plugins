"""Regression coverage for historical identity matching and task suspension."""
import os
import signal
import unittest
from unittest.mock import patch

import attribution
import processes


class DashboardFeatures(unittest.TestCase):
    def test_contributors_are_ranked_and_keep_start_identity(self):
        rows=[dict(pid=10,start=1,cpu=2),dict(pid=20,start=2,cpu=8),
              dict(pid=30,start=3,cpu=None)]
        self.assertEqual(attribution.contributor_ids(rows,'cpu',1),{(20,2)})
        self.assertEqual(attribution.contributor_ids(rows,'network'),set())
        rows[1]['members']=[dict(pid=20,start=2),dict(pid=21,start=4)]
        self.assertEqual(attribution.contributor_ids(rows,'cpu',1),{(20,2),(21,4)})

    def test_pause_resume_use_identity_checked_pidfds(self):
        target=dict(pid=999999,start=42,uid=os.getuid())
        for pause,expected in [(True,signal.SIGSTOP),(False,signal.SIGCONT)]:
            with self.subTest(pause=pause), patch.object(os,'pidfd_open',return_value=123), patch.object(os,'close') as close, patch.object(processes,'read_process',return_value=target), patch.object(signal,'pidfd_send_signal') as send:
                processes.terminate([target],pause=pause)
                send.assert_called_once_with(123,expected)
                close.assert_called_once_with(123)

    def test_pause_rejects_recycled_pid(self):
        target=dict(pid=999999,start=42,uid=os.getuid())
        with patch.object(os,'pidfd_open',return_value=123), patch.object(os,'close'), patch.object(processes,'read_process',return_value={**target,'start':43}), patch.object(signal,'pidfd_send_signal') as send:
            with self.assertRaises(ProcessLookupError): processes.terminate([target],pause=True)
            send.assert_not_called()
