"""Installr release verification, discovery, deployment, and private backups."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRUSTED_KEY = HERE / 'vcsoc-public.pem'
MARKER = 'installr.json'
SIGNATURE = 'installr.json.sig'
SKIP = {'.git', '__pycache__', 'node_modules', '.venv', 'venv', 'tests', '.pytest_cache'}


def roots():
    return {name: Path(os.environ.get(env, Path.home()/fallback)) for name,env,fallback in (
        ('config','XDG_CONFIG_HOME','.config'),('data','XDG_DATA_HOME','.local/share'),('state','XDG_STATE_HOME','.local/state'))}


def installed_root(): return roots()['config']/'omarchy/plugins'

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024),b''): h.update(block)
    return h.hexdigest()


def safe_relative(value):
    p=Path(value)
    if not value or p.is_absolute() or '..' in p.parts or value != p.as_posix():
        raise ValueError('Unsafe relative path: '+str(value))
    return p


def regular_file(directory, name):
    path=directory/safe_relative(name)
    if any(p.is_symlink() for p in [path,*list(path.parents)[:len(Path(name).parts)-1]]):
        raise ValueError('Symbolic links are not signed files: '+name)
    if not path.is_file() or not path.resolve().is_relative_to(directory.resolve()):
        raise ValueError('Missing or unsafe release file: '+name)
    return path


RUNTIME_VARIABLES = ('LD_LIBRARY_PATH', 'PYTHONHOME', 'PYTHONPATH', 'GI_TYPELIB_PATH',
                     'GSETTINGS_SCHEMA_DIR', 'GDK_PIXBUF_MODULE_FILE', 'GIO_EXTRA_MODULES',
                     'FONTCONFIG_PATH', 'XDG_DATA_DIRS', 'GSK_RENDERER')


def host_environment():
    """Never inject bundled GTK/Python libraries into host Omarchy commands."""
    environment = dict(os.environ)
    if environment.get('INSTALLR_RUNTIME_DIR'):
        for name in RUNTIME_VARIABLES:
            original = environment.get('INSTALLR_HOST_' + name, '__UNSET__')
            if original == '__UNSET__': environment.pop(name, None)
            else: environment[name] = original
        environment.pop('INSTALLR_RUNTIME_DIR', None)
        for name in ('APPDIR', 'APPIMAGE', 'OWD'): environment.pop(name, None)
        for name in RUNTIME_VARIABLES: environment.pop('INSTALLR_HOST_' + name, None)
    return environment


def default_library():
    bundled = HERE / 'plugins'
    return bundled if bundled.is_dir() else HERE.parent


def require_omarchy():
    if not shutil.which('omarchy') or not shutil.which('omarchy-shell'):
        raise RuntimeError('Installing/removing these plugins requires Omarchy and omarchy-shell. Browsing, signature verification, and backups remain available on other Linux desktops.')


def command(args, timeout=600):
    args = [str(a) for a in args]
    runtime = os.environ.get('INSTALLR_RUNTIME_DIR')
    if runtime and args[0] == 'openssl':
        args[0] = str(Path(runtime) / 'usr/bin/openssl')
        environment = dict(os.environ)
    else:
        environment = host_environment()
    result=subprocess.run(args,capture_output=True,text=True,timeout=timeout,env=environment)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or 'Command failed')
    return result.stdout.strip()


def verify(directory, key=TRUSTED_KEY, content=True):
    directory=Path(directory).resolve()
    marker=regular_file(directory,MARKER)
    signature=regular_file(directory,SIGNATURE)
    if marker.stat().st_size>4*1024*1024: raise ValueError('Oversized release marker')
    command(['openssl','pkeyutl','-verify','-pubin','-inkey',key,'-rawin','-in',marker,'-sigfile',signature],30)
    metadata=json.loads(marker.read_text())
    if metadata.get('schemaVersion')!=1 or metadata.get('publisher')!='vcsoc': raise ValueError('Unknown release schema/publisher')
    if not re.fullmatch(r'[a-z0-9][a-z0-9.-]*',metadata.get('id','')): raise ValueError('Invalid plugin ID')
    files=metadata.get('files')
    if not isinstance(files,dict) or 'manifest.json' not in files: raise ValueError('Missing release file inventory')
    for name,checksum in files.items():
        safe_relative(name)
        if not isinstance(checksum,str) or not re.fullmatch('[0-9a-f]{64}',checksum): raise ValueError('Invalid file checksum')
        if content and digest(regular_file(directory,name))!=checksum: raise ValueError('Modified release file: '+name)
    for action in ('install','uninstall'):
        script=metadata.get(action)
        if script and script not in files: raise ValueError('Unsigned action script')
    for item in metadata.get('config',[]):
        if item.get('root') not in roots(): raise ValueError('Unknown backup root')
        safe_relative(item['path'])
    if content:
        # Detect injected modules as well as edits to inventoried modules.
        # Generated dependency trees remain outside the release guarantee.
        for folder,dirs,names in os.walk(directory,followlinks=False):
            dirs[:]=[d for d in dirs if d not in SKIP and not d.startswith('.')]
            if any((Path(folder)/d).is_symlink() for d in dirs): raise ValueError('Symlinked release directory')
            for name in names:
                if name in (MARKER,SIGNATURE,'.env','.gitignore') or '.bak' in name or name.endswith(('.pyc','.log')): continue
                relative=(Path(folder)/name).relative_to(directory).as_posix()
                if relative not in files: raise ValueError('Unsigned extra release file: '+relative)
        manifest=json.loads((directory/'manifest.json').read_text())
        if manifest['id']!=metadata['id']: raise ValueError('Plugin ID mismatch')
    return metadata


def discover(search_root, installed=None):
    """Discover nested source projects and installed plugins without following links."""
    installed=Path(installed or installed_root())
    found={}
    for base,kind in ((Path(search_root),'source'),(installed,'installed')):
        if not base.is_dir(): continue
        for folder,dirs,files in os.walk(base,followlinks=False):
            dirs[:]=[d for d in dirs if d not in SKIP and not d.startswith('.') and not (Path(folder)/d).is_symlink()]
            if MARKER not in files: continue
            directory=Path(folder)
            try:
                meta=verify(directory)
                entry=found.setdefault(meta['id'],{'id':meta['id'],'name':meta.get('name',meta['id']),'source':None,'installed':None,'problems':[]})
                if entry[kind] and entry[kind]!=str(directory): entry['problems'].append('Duplicate '+kind+' release: '+str(directory))
                else: entry[kind]=str(directory)
                entry[kind+'Version']=meta.get('version','unknown')
                entry['signed']=True
            except Exception as error:
                # A valid signature can identify a locally modified deployment,
                # but its scripts must not be executed.
                try:
                    meta=verify(directory,content=False)
                    ident=meta['id']
                except Exception:
                    ident='untrusted:'+str(directory)
                entry=found.setdefault(ident,{'id':ident,'name':directory.name,'source':None,'installed':None,'problems':[]})
                entry['problems'].append(kind+': '+str(error))
                if kind=='installed': entry['modifiedInstalled']=str(directory)
            dirs[:]=[]
    # Report older installed copies without claiming they are signed.
    for entry in found.values():
        if entry['id'].startswith('untrusted:'): continue
        legacy=installed/entry['id']
        if legacy.is_dir() and not entry.get('installed') and not entry.get('modifiedInstalled'):
            entry['legacyInstalled']=str(legacy)
    return sorted(found.values(),key=lambda x:x['name'].casefold())


def stage(directory, target):
    meta=verify(directory)
    for name in [*meta['files'],MARKER,SIGNATURE]:
        source=regular_file(Path(directory),name)
        dest=target/name; dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(source,dest)
    # Verify the exact copy that will execute, not just the original tree.
    verify(target)
    return meta


def install(directory):
    require_omarchy()
    with tempfile.TemporaryDirectory(prefix='installr-release-') as tmp:
        staged=Path(tmp); meta=stage(directory,staged)
        target=installed_root()/meta['id']
        if target.exists(): raise ValueError('Already installed. Back up and uninstall before installing this release.')
        command(['omarchy','plugin','validate',staged])
        if meta.get('install'):
            output=command(['bash',staged/meta['install']],1200)
        else:
            shutil.copytree(staged,target)
            command(['omarchy-shell','shell','rescanPlugins'])
            output=command(['omarchy','plugin','enable',meta['id']])
        if not target.is_dir(): raise RuntimeError('Installer did not create the expected plugin directory')
        # Existing installers may not copy signature files. Deploy the signed
        # inventory explicitly; retain generated dependencies and user data.
        for name in [*meta['files'],MARKER,SIGNATURE]:
            dest=target/name
            if dest.is_symlink() or any(p.is_symlink() for p in dest.parents if p!=target.parent):
                raise ValueError('Refusing a symlink in installed release')
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(staged/name,dest)
        verify(target)
        command(['omarchy-shell','shell','rescanPlugins'])
        return output or 'Installed '+meta['id']


def uninstall(directory):
    require_omarchy()
    with tempfile.TemporaryDirectory(prefix='installr-release-') as tmp:
        staged=Path(tmp); meta=stage(directory,staged)
        if not (installed_root()/meta['id']).is_dir(): raise ValueError('Plugin is not installed')
        if meta.get('uninstall'): output=command(['bash',staged/meta['uninstall']],1200)
        else:
            command(['omarchy','plugin','disable',meta['id']])
            output=command(['omarchy','plugin','remove',meta['id'],'--yes'])
        if (installed_root()/meta['id']).exists(): raise RuntimeError('Uninstaller left the plugin directory in place; inspect its output: '+output)
        return output or 'Uninstalled '+meta['id']


def backup(directory):
    # Metadata must be signed, but locally edited code does not invalidate the
    # author's declared configuration paths. No code is run during backup.
    meta=verify(directory,content=False)
    destination=roots()['data']/'installr/backups'
    destination.mkdir(parents=True,exist_ok=True,mode=0o700)
    archive=destination/(meta['id']+'-'+time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:8]+'.tar.gz')
    report={'plugin':meta['id'],'version':meta['version'],'created':time.time(),'missing':[],'skippedSymlinks':[]}
    try:
        with archive.open('xb') as stream:
            archive.chmod(0o600)
            with tarfile.open(fileobj=stream,mode='w:gz') as tar:
                def add_file(path,arcname):
                    if path.is_symlink() or any(p.is_symlink() for p in path.parents):
                        report['skippedSymlinks'].append(str(path)); return
                    if path.is_file(): tar.add(path,arcname=arcname,recursive=False)
                for item in meta.get('config',[]):
                    base=roots()[item['root']]; path=base/safe_relative(item['path'])
                    if not path.exists(): report['missing'].append(str(path)); continue
                    if path.is_symlink(): report['skippedSymlinks'].append(str(path)); continue
                    if path.is_dir():
                        for folder,dirs,files in os.walk(path,followlinks=False):
                            dirs[:]=[d for d in dirs if not (Path(folder)/d).is_symlink()]
                            for file in files:
                                f=Path(folder)/file; add_file(f,item['root']+'/'+f.relative_to(base).as_posix())
                    else: add_file(path,item['root']+'/'+item['path'])
                # Include only this plugin's bar entries, not unrelated shell settings.
                shell=roots()['config']/'omarchy/shell.json'
                if shell.is_file():
                    config=json.loads(shell.read_text())
                    layout=config.get('bar',{}).get('layout',{})
                    report['barEntries']={section:[e for e in entries if isinstance(e,dict) and e.get('id')==meta['id']] for section,entries in layout.items() if isinstance(entries,list)}
                    report['pluginEntries']=[e for e in config.get('plugins',[]) if e==meta['id'] or isinstance(e,dict) and e.get('id')==meta['id']]
                import io
                payload=json.dumps(report,indent=2).encode()
                info=tarfile.TarInfo('backup.json'); info.size=len(payload); info.mode=0o600
                tar.addfile(info,io.BytesIO(payload))
        return str(archive)
    except Exception:
        archive.unlink(missing_ok=True); raise


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['scan','verify','install','uninstall','backup'])
    parser.add_argument('path',nargs='?',default=str(default_library()))
    args=parser.parse_args()
    try:
        result={'scan':discover,'verify':verify,'install':install,'uninstall':uninstall,'backup':backup}[args.action](Path(args.path))
        print(json.dumps(result,indent=2))
    except Exception as error:
        parser.exit(1,str(error)+'\n')

if __name__=='__main__': main()
