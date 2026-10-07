"""Read-only Hyprland window selection and scoped floating."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import window_picker


class WindowPickerTests(unittest.TestCase):
    def test_floats_only_own_validated_client(self):
        own={'pid':os.getpid(),'class':'org.omarchy.community.syobs','address':'0xABC','floating':False}
        with patch.object(window_picker,'query',side_effect=[[{'pid':12,'class':'foot','address':'0x123'},own],own]), patch.object(window_picker.subprocess,'run') as run:
            self.assertTrue(window_picker.float_own_window())
            args=run.call_args.args[0]
            self.assertEqual(args[:2],['hyprctl','dispatch'])
            self.assertIn('address:0xABC',args[2])
            self.assertIn("action = 'float'",args[2])
        with patch.object(window_picker,'query',side_effect=[[own],{'address':'0x123','pid':12}]), patch.object(window_picker.subprocess,'run') as run:
            self.assertFalse(window_picker.float_own_window())
            run.assert_not_called()
        with patch.object(window_picker,'query',return_value=[{**own,'address':"0x123'); os.execute('evil"}]), patch.object(window_picker.subprocess,'run') as run:
            self.assertFalse(window_picker.float_own_window())
            run.assert_not_called()
        with patch.object(window_picker,'query',return_value=[{**own,'floating':True}]), patch.object(window_picker.subprocess,'run') as run:
            self.assertTrue(window_picker.float_own_window())
            run.assert_not_called()

    def test_pointer_hit_test_ignores_focus_stuck_on_syobs_during_drag(self):
        clients=[{'pid':os.getpid(),'address':'0xabc','mapped':True,'visible':True,'at':[0,0],'size':[200,200],'focusHistoryID':0},
                 {'pid':1234,'address':'0xdef','mapped':True,'visible':True,'at':[300,300],'size':[400,300],'focusHistoryID':1,'title':'Popup owner'}]
        with patch.object(window_picker,'query',side_effect=[{'x':350,'y':330},clients]):
            self.assertEqual(window_picker.window_at_pointer()['pid'],1234)
        with patch.object(window_picker,'query',side_effect=[{'x':250,'y':210},clients,clients[1]]):
            self.assertEqual(window_picker.window_at_pointer()['pid'],1234)  # popup outside owner rectangle
        with patch.object(window_picker,'query',side_effect=[{'x':250,'y':210},clients,clients[0]]):
            self.assertIsNone(window_picker.window_at_pointer())
        with patch.object(window_picker,'query',side_effect=[{'x':350,'y':330},[{**clients[1],'mapped':False}],clients[0]]):
            self.assertIsNone(window_picker.window_at_pointer())

    def test_unbind_only_matching_temporary_watcher(self):
        matching={'key':'mouse:272','modmask':0,'submap':'',
                  'description':window_picker.DESCRIPTION+'owned'}
        with patch.object(window_picker,'query',return_value=[matching]),patch.object(window_picker.subprocess,'run') as run:
            self.assertFalse(window_picker.remove_own_bind('other'))
            run.assert_not_called()
            self.assertTrue(window_picker.remove_own_bind('owned'))
            self.assertEqual(run.call_args.args[0],['hyprctl','eval','hl.unbind("mouse:272")'])
        with patch.object(window_picker,'query',return_value=[matching,{**matching,'description':'another'}]),patch.object(window_picker.subprocess,'run') as run:
            self.assertFalse(window_picker.remove_own_bind('owned'))
            run.assert_not_called()

    def test_picker_matches_exact_pid_only(self):
        class Row:
            payload={'members':[{'pid':1234},{'pid':5678}]}
        self.assertEqual(window_picker.matching_row([Row()],5678),0)
        for invalid in (None,'5678',0,-1,9999):
            self.assertIsNone(window_picker.matching_row([Row()],invalid))

    def test_active_window_rejects_untrusted_address(self):
        with patch.object(window_picker,'query',return_value={'pid':10,'address':'0x1;bad'}):
            self.assertIsNone(window_picker.active_window())


if __name__=='__main__': unittest.main()
