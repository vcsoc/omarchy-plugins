#!/usr/bin/env python3
"""Build the x86_64 Installr AppImage using a clean Ubuntu 22.04 container."""
import argparse
import json
import os
import shutil
import subprocess
import tempfile
import urllib.request
from pathlib import Path
import core

HERE=Path(__file__).resolve().parent
TOOLS={
 'appimagetool.AppImage':('https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage','a6d71e2b6cd66f8e8d16c37ad164658985e0cf5fcaa950c90a482890cb9d13e0'),
 'runtime-x86_64':('https://github.com/AppImage/type2-runtime/releases/download/continuous/runtime-x86_64','1cc49bcf1e2ccd593c379adb17c9f85a36d619088296504de95b1d06215aebbf'),
}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sign-key',type=Path,help='Optional host-only Ed25519 private key; never passed to Docker')
    options=parser.parse_args()
    if options.sign_key:
        if options.sign_key.stat().st_mode & 0o077: raise SystemExit('Signing key permissions must be 0600.')
    if os.uname().machine!='x86_64': raise SystemExit('This recipe currently builds x86_64 only.')
    if not shutil.which('docker'): raise SystemExit('Docker is required for the Ubuntu 22.04 build baseline.')
    output=HERE/'dist'; output.mkdir(exist_ok=True)
    cache=HERE/'.build-tools'; cache.mkdir(exist_ok=True)
    for name,(url,checksum) in TOOLS.items():
        path=cache/name
        if not path.exists():
            print('Downloading '+url,flush=True)
            urllib.request.urlretrieve(url,path)
        if core.digest(path)!=checksum: raise SystemExit('Tool checksum mismatch: '+name+'. Review upstream release before updating the pin.')
    with tempfile.TemporaryDirectory(prefix='installr-appimage-input-') as folder:
        context=Path(folder); app=context/'application'; app.mkdir()
        for name in ('app.py','core.py','ui.py','README.md','LICENSE','vcsoc-public.pem'):
            shutil.copy2(HERE/name,app/name)
        plugins=app/'plugins'; plugins.mkdir()
        for marker in sorted(HERE.parent.glob('*/installr.json')):
            target=plugins/marker.parent.name; target.mkdir()
            core.stage(marker.parent,target)
        if len(list(plugins.iterdir()))!=13: raise SystemExit('Expected 13 signed source projects.')
        shutil.copytree(HERE/'packaging',context/'packaging')
        shutil.copytree(cache,context/'tools')
        subprocess.run(['docker','build','--platform','linux/amd64','-t','vcsoc/installr-appimage:ubuntu22',str(HERE/'packaging')],check=True)
        subprocess.run(['docker','run','--rm','--platform','linux/amd64','--user',f'{os.getuid()}:{os.getgid()}',
                        '-v',str(context)+':/input:ro','-v',str(output)+':/output','vcsoc/installr-appimage:ubuntu22'],check=True)
    artifact=output/'Installr-0.1.0-x86_64.AppImage'
    (output/(artifact.name+'.sha256')).write_text(core.digest(artifact)+'  '+artifact.name+'\n')
    (output/'build-tools.json').write_text(json.dumps(TOOLS,indent=2)+'\n')
    shutil.copy2(HERE/'vcsoc-public.pem',output/'vcsoc-public.pem')
    signature=output/(artifact.name+'.sig')
    signature.unlink(missing_ok=True)
    if options.sign_key:
        core.command(['openssl','pkeyutl','-sign','-inkey',options.sign_key,'-rawin','-in',artifact,'-out',signature])
        core.command(['openssl','pkeyutl','-verify','-pubin','-inkey',HERE/'vcsoc-public.pem','-rawin','-in',artifact,'-sigfile',signature])
    print('Built '+str(artifact))

if __name__=='__main__': main()
