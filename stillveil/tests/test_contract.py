"""Static boundaries only; no service loading or host configuration changes."""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ContractTests(unittest.TestCase):
    def test_native_snapshot_is_unmodified(self):
        provenance = json.loads((ROOT/'provenance.json').read_text())
        self.assertEqual(hashlib.sha256((ROOT/'Service.qml').read_bytes()).hexdigest(), provenance['nativeServiceSha256'])
        self.assertFalse(provenance['nativeServiceModified'])

    def test_manifest_replaces_native_service(self):
        manifest = json.loads((ROOT/'manifest.json').read_text())
        self.assertEqual(manifest['omarchy']['clonedFrom'], 'omarchy.lock')
        self.assertEqual(manifest['kinds'], ['service'])
        self.assertTrue(manifest['keepLoaded'])
        self.assertTrue((ROOT/manifest['entryPoints']['service']).is_file())

    def test_visual_components_have_no_security_or_process_capability(self):
        for name in ('Preview.qml', 'LockFace.qml', 'LockView.qml'):
            code = (ROOT/name).read_text()
            for forbidden in ('import Quickshell.Services.Pam', 'import Quickshell.Io', 'import Quickshell.Wayland', 'WlSessionLock {', 'PamContext {', 'Process {', 'IpcHandler {', 'finishUnlock('):
                self.assertNotIn(forbidden, code, name)

    def test_preview_never_loads_security_service(self):
        code = (ROOT/'Preview.qml').read_text()
        self.assertIn('inputEnabled: false', code)
        self.assertIn('Window {', code)
        self.assertIn('preview: true', code)
        self.assertNotIn('source:', code)
        self.assertNotIn('Service {', code)
        self.assertNotIn('import Quickshell', code)

    def test_view_contract_has_native_properties_and_signals(self):
        code = (ROOT/'LockFace.qml').read_text() + (ROOT/'LockView.qml').read_text()
        for prop in ('backgroundPath', 'backgroundVersion', 'fingerprintConfigured', 'authenticatingPassword', 'failureMessage', 'failedAttempts', 'inputEnabled', 'loadBackground', 'passwordText'):
            self.assertRegex(code, r'property \w+ ' + prop + ':')
        for signal in ('submitPassword', 'passwordTextEdited', 'clearFailureRequested', 'wakeRequested'):
            self.assertIn('signal ' + signal + '(', code)


if __name__ == '__main__': unittest.main()
