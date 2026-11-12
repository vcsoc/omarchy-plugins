import sys
import unittest
from unittest.mock import Mock, patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app


class StatusPillTests(unittest.TestCase):
    def test_signed_installed_release(self):
        self.assertEqual(app.installation_state({'installed':'/plugins/demo'}),'installed')
    def test_modified_and_legacy_copies_are_still_installed(self):
        for key in ('modifiedInstalled','legacyInstalled'):
            self.assertEqual(app.installation_state({key:'/plugins/demo'}),'installed')
    def test_source_release_alone_is_not_installed(self):
        self.assertEqual(app.installation_state({'source':'/library/demo','installed':None}),'not installed')
    def test_install_button_invokes_its_callback(self):
        callback=Mock()
        with patch.object(app.Gtk,'Button') as button:
            pill=app.status_pill({'source':'/library/demo'},callback)
        self.assertEqual(button.call_args.kwargs['label'],'install')
        pill.set_sensitive.assert_called_once_with(True)
        signal,handler=pill.connect.call_args.args
        self.assertEqual(signal,'clicked')
        handler(pill)
        callback.assert_called_once_with()
    def test_untrusted_plugin_cannot_be_installed_from_pill(self):
        with patch.object(app.Gtk,'Button'):
            pill=app.status_pill({'source':None},Mock())
        pill.set_sensitive.assert_called_once_with(False)
        pill.connect.assert_not_called()
    def test_installed_click_only_reveals_slider(self):
        uninstall=Mock()
        with patch.object(app.Gtk,'Button') as button, patch.object(app.Gtk,'Stack') as stack, patch.object(app,'uninstall_slider') as slider:
            app.status_pill({'installed':'/plugins/demo'},Mock(),uninstall)
            self.assertEqual(button.call_args.kwargs['label'],'installed')
            button.return_value.connect.call_args.args[1](button.return_value)
            stack.return_value.set_visible_child_name.assert_called_with('confirm')
            uninstall.assert_not_called()
            slider.call_args.args[0]()
            uninstall.assert_called_once_with()
            stack.return_value.set_visible_child_name.assert_called_with('status')
    def test_partial_slide_and_click_do_not_confirm(self):
        for distance,travel in ((0,182),(80,182),(170,182),(0,0)):
            self.assertFalse(app.slide_complete(distance,travel))
        self.assertTrue(app.slide_complete(182,182))
    def test_modified_installed_without_signed_source_is_disabled(self):
        with patch.object(app.Gtk,'Button') as button:
            app.status_pill({'modifiedInstalled':'/plugins/demo'},Mock(),Mock())
        button.return_value.set_sensitive.assert_called_once_with(False)
        button.return_value.connect.assert_not_called()
    def test_absent_or_empty_paths_are_not_installed(self):
        self.assertEqual(app.installation_state({}),'not installed')
        self.assertEqual(app.installation_state({'installed':''}),'not installed')

if __name__=='__main__': unittest.main()
