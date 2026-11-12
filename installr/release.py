"""Publisher-only Ed25519 release signing. Private keys stay outside plugin trees."""
import argparse
import json
import os
from pathlib import Path
from core import HERE, MARKER, SIGNATURE, SKIP, command, digest, verify


def sign(directory,key):
    directory=Path(directory).resolve(); key=Path(key).resolve()
    if key.is_relative_to(directory): raise ValueError('Private key must not be inside a plugin')
    if key.stat().st_mode & 0o077: raise ValueError('Private key must be readable only by its owner (chmod 600)')
    meta=json.loads((directory/MARKER).read_text())
    files={}
    for folder,dirs,names in os.walk(directory,followlinks=False):
        dirs[:]=[d for d in dirs if d not in SKIP and not d.startswith('.') and not (Path(folder)/d).is_symlink()]
        for name in names:
            path=Path(folder)/name
            if name in (MARKER,SIGNATURE,'.gitignore') or name=='.env' or '.bak' in name or name.endswith(('.pyc','.log')): continue
            if path.is_symlink(): raise ValueError('Release cannot contain symlinks: '+str(path))
            if path.is_file(): files[path.relative_to(directory).as_posix()]=digest(path)
    meta['files']=dict(sorted(files.items()))
    (directory/MARKER).write_text(json.dumps(meta,indent=2,sort_keys=True)+'\n')
    command(['openssl','pkeyutl','-sign','-inkey',key,'-rawin','-in',directory/MARKER,'-out',directory/SIGNATURE],30)
    verify(directory)
    return meta['id']


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['init-key','sign'])
    parser.add_argument('--key',required=True)
    parser.add_argument('directories',nargs='*')
    args=parser.parse_args(); key=Path(args.key).expanduser()
    if args.action=='init-key':
        if key.exists() or (HERE/'vcsoc-public.pem').exists(): raise ValueError('Key already exists; refusing to replace trust')
        key.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        previous=os.umask(0o077)
        try: command(['openssl','genpkey','-algorithm','ED25519','-out',key])
        finally: os.umask(previous)
        command(['openssl','pkey','-in',key,'-pubout','-out',HERE/'vcsoc-public.pem'])
        print('Public key SHA256: '+digest(HERE/'vcsoc-public.pem'))
    else:
        for directory in args.directories: print('Signed '+sign(directory,key))

if __name__=='__main__': main()
