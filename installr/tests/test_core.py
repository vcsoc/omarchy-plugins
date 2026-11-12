import json
import os
import sys
import tarfile
import tempfile
import unittest
from functools import partial
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import core


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name); self.project=self.base/'library/demo'; self.project.mkdir(parents=True)
        self.private=self.base/'private.pem'; self.public=self.base/'public.pem'
        core.command(['openssl','genpkey','-algorithm','ED25519','-out',self.private])
        core.command(['openssl','pkey','-in',self.private,'-pubout','-out',self.public])
        (self.project/'manifest.json').write_text('{"id":"demo"}')
        (self.project/'app.py').write_text('print("hello")\n')
        self.meta={'schemaVersion':1,'publisher':'vcsoc','id':'demo','name':'Demo','version':'1','install':None,'uninstall':None,'config':[{'root':'data','path':'demo'}],'files':{n:core.digest(self.project/n) for n in ('manifest.json','app.py')}}
        self.sign()
        self.original_verify=core.verify
        self.patch=patch.object(core,'verify',partial(self.original_verify,key=self.public)); self.patch.start(); self.addCleanup(self.patch.stop)
    def sign(self):
        (self.project/core.MARKER).write_text(json.dumps(self.meta))
        core.command(['openssl','pkeyutl','-sign','-inkey',self.private,'-rawin','-in',self.project/core.MARKER,'-out',self.project/core.SIGNATURE])
    def test_valid_release(self): self.assertEqual(core.verify(self.project)['id'],'demo')
    def test_modified_code_is_rejected(self):
        (self.project/'app.py').write_text('bad')
        with self.assertRaisesRegex(ValueError,'Modified'): core.verify(self.project)
    def test_modified_metadata_is_rejected(self):
        (self.project/core.MARKER).write_text('{}')
        with self.assertRaises(RuntimeError): core.verify(self.project)
    def test_wrong_publisher_key_is_rejected(self):
        other=self.base/'other.pem'; pub=self.base/'other-public.pem'
        core.command(['openssl','genpkey','-algorithm','ED25519','-out',other])
        core.command(['openssl','pkey','-in',other,'-pubout','-out',pub])
        with self.assertRaises(RuntimeError): self.original_verify(self.project,key=pub)
    def test_signed_traversal_is_rejected(self):
        self.meta['config']=[{'root':'data','path':'../secrets'}]; self.sign()
        with self.assertRaises(ValueError): core.verify(self.project)
    def test_symlink_code_is_rejected(self):
        external=self.base/'external.py'; external.write_text('print("hello")\n')
        (self.project/'app.py').unlink(); (self.project/'app.py').symlink_to(external)
        with self.assertRaises(ValueError): core.verify(self.project)
    def test_stage_rejects_unsigned_extras(self):
        (self.project/'evil.py').write_text('bad')
        staged=self.base/'stage'; staged.mkdir()
        with self.assertRaisesRegex(ValueError,'Unsigned extra'): core.stage(self.project,staged)
        self.assertFalse((staged/'evil.py').exists())
    def test_unsigned_action_script_is_rejected(self):
        self.meta['install']='evil.sh'; self.sign()
        with self.assertRaisesRegex(ValueError,'Unsigned'): core.verify(self.project)
    def test_nested_discovery_and_legacy_status(self):
        installed=self.base/'installed'; (installed/'demo').mkdir(parents=True)
        results=core.discover(self.base/'library',installed)
        self.assertEqual(len(results),1); self.assertTrue(results[0]['source'])
        self.assertTrue(results[0]['legacyInstalled']); self.assertFalse(results[0]['installed'])
    def test_backup_is_private_and_skips_symlinks(self):
        data=self.base/'data'; (data/'demo').mkdir(parents=True)
        (data/'demo/config.json').write_text('{"value":42}')
        (data/'secret').write_text('secret'); (data/'demo/link').symlink_to(data/'secret')
        config=self.base/'config'; config.mkdir()
        with patch.object(core,'roots',return_value={'data':data,'config':config,'state':self.base/'state'}):
            archive=Path(core.backup(self.project))
        self.assertEqual(archive.stat().st_mode & 0o777,0o600)
        with tarfile.open(archive) as tar:
            self.assertIn('data/demo/config.json',tar.getnames())
            self.assertNotIn('data/demo/link',tar.getnames())
            report=json.load(tar.extractfile('backup.json'))
            self.assertTrue(report['skippedSymlinks'])
    def test_native_install_and_uninstall_workflow(self):
        import shutil
        target=self.base/'installed'
        original_command=core.command
        calls=[]
        def fake_command(args,timeout=600):
            if args[0]=='openssl': return original_command(args,timeout)
            calls.append([str(a) for a in args])
            if args[:3]==['omarchy','plugin','remove']: shutil.rmtree(target/args[3])
            return 'ok'
        with patch.object(core,'require_omarchy'), patch.object(core,'installed_root',return_value=target), patch.object(core,'command',side_effect=fake_command):
            core.install(self.project)
            self.assertEqual(core.verify(target/'demo')['id'],'demo')
            with self.assertRaisesRegex(ValueError,'Already installed'): core.install(self.project)
            core.uninstall(target/'demo')
        self.assertFalse((target/'demo').exists())
        self.assertIn(['omarchy','plugin','enable','demo'],calls)
        self.assertIn(['omarchy','plugin','remove','demo','--yes'],calls)

    def test_modified_installation_has_backup_metadata_but_no_executable_trust(self):
        (self.project/'app.py').write_text('modified')
        results=core.discover(self.base/'empty',self.base/'library')
        self.assertTrue(results[0]['modifiedInstalled'])
        self.assertIsNone(results[0]['installed'])

if __name__=='__main__': unittest.main()
