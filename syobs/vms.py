"""Manage detected Docker-backed VMs by immutable container ID, not root PID."""
import json
import re
import subprocess
import time
from pathlib import Path

DOCKER='/usr/bin/docker'
FORMAT='{"id":{{json .Id}},"name":{{json .Name}},"image":{{json .Config.Image}},"state":{{json .State}}}'
_CACHE=(0,[])


def command(parts,timeout=5):
    result=subprocess.run(parts,capture_output=True,text=True,timeout=timeout)
    if result.returncode: raise RuntimeError(result.stderr.strip() or 'VM manager command failed')
    return result.stdout.strip()


def inspect(ident):
    if not re.fullmatch('[0-9a-f]{64}',ident): raise ValueError('Invalid container identity')
    data=json.loads(command([DOCKER,'inspect','--format',FORMAT,ident]))
    if data.get('id')!=ident: raise ValueError('VM container identity changed')
    return data


def is_qemu(item):
    return Path(item.get('command','').split(' ',1)[0]).name.startswith('qemu-system-')


def scan(processes,root=Path('/proc')):
    result=[]
    for item in processes.values():
        if not is_qemu(item): continue
        vm={'pid':item['pid'],'start':item['start'],'label':item['label'],'memory':item['memory'],
            'manager':None,'error':None,'id':None,'running':True}
        try:
            group=(root/str(item['pid'])/'cgroup').read_text()
            match=re.search(r'docker[-/]([0-9a-f]{64})(?:\.scope|/|$)',group,re.M)
            if not match: raise ValueError('No supported VM manager found. Use the VM’s original manager.')
            data=inspect(match[1]); state=data['state']
            if not state.get('Running'): continue
            vm.update(id=data['id'],manager='docker',name=data['name'].lstrip('/'),image=data['image'],
                      started=state['StartedAt'],running=state['Running'])
            vm['label']='Windows VM' if vm['name']=='omarchy-windows' else vm['label']
        except (OSError,ValueError,RuntimeError,subprocess.SubprocessError,KeyError) as exc:
            vm['error']=str(exc)
        result.append(vm)
    return result


def sample(processes):
    global _CACHE
    if time.monotonic()-_CACHE[0]>=5:
        values=scan(processes); _CACHE=(time.monotonic(),values)
    # Do not keep presenting a cached VM after its host PID has gone away.
    return [vm for vm in _CACHE[1] if vm['pid'] in processes and processes[vm['pid']]['start']==vm['start']]


def stop(vm,force=False):
    if vm.get('manager')!='docker' or vm.get('error'): raise ValueError('This VM has no accessible supported manager')
    current=inspect(vm['id'])
    if not current['state'].get('Running'): return 'The VM is already stopped.'
    if current['state'].get('StartedAt')!=vm['started']:
        raise ValueError('The VM restarted after you selected it. Refresh and confirm again; nothing was stopped.')
    if force:
        command([DOCKER,'kill','--signal=KILL',vm['id']],timeout=30)
    else:
        # Dockurr's container shutdown handler requests guest shutdown. Docker
        # forcibly terminates after this timeout; the confirmation discloses it.
        command([DOCKER,'stop','--time=120',vm['id']],timeout=150)
    try: running=inspect(vm['id'])['state'].get('Running')
    except (RuntimeError,ValueError,KeyError):
        return 'Stop command completed; the container could not be re-inspected. Check the VM manager.'
    return 'The VM is stopped. Its disks and saved data were not removed.' if not running else 'Stop command completed, but the manager reports the VM running. It may have restarted.'
