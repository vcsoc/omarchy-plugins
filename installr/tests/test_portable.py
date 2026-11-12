import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import core


class PortableTests(unittest.TestCase):
    def test_host_commands_do_not_inherit_portable_libraries(self):
        environment={'INSTALLR_RUNTIME_DIR':'/tmp/AppDir','LD_LIBRARY_PATH':'/tmp/AppDir/usr/lib',
                     'PYTHONHOME':'/tmp/AppDir/usr','GI_TYPELIB_PATH':'/tmp/AppDir/usr/lib',
                     'INSTALLR_HOST_LD_LIBRARY_PATH':'/custom/host/lib',
                     'APPDIR':'/tmp/AppDir','APPIMAGE':'/home/me/Installr.AppImage',
                     'PATH':'/usr/bin','HOME':'/home/me'}
        with patch.dict(os.environ,environment,clear=True): cleaned=core.host_environment()
        self.assertEqual(cleaned['LD_LIBRARY_PATH'],'/custom/host/lib')
        self.assertEqual(cleaned['PATH'],'/usr/bin')
        self.assertNotIn('PYTHONHOME',cleaned)
        self.assertNotIn('GI_TYPELIB_PATH',cleaned)
        self.assertNotIn('APPDIR',cleaned)
        self.assertFalse(any(name.startswith('INSTALLR_') for name in cleaned))
    def test_signature_commands_use_bundled_openssl(self):
        with patch.dict(os.environ,{'INSTALLR_RUNTIME_DIR':'/portable'}), patch.object(core.subprocess,'run') as run:
            run.return_value.returncode=0; run.return_value.stdout='verified'
            core.command(['openssl','version'])
        self.assertEqual(run.call_args.args[0][0],'/portable/usr/bin/openssl')
    def test_non_omarchy_system_has_clear_install_error(self):
        with patch.object(core.shutil,'which',return_value=None):
            with self.assertRaisesRegex(RuntimeError,'requires Omarchy'): core.require_omarchy()

if __name__=='__main__': unittest.main()
