"""Local /proc telemetry and identity-checked, pidfd-based task termination."""
import os
import pwd
import signal
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=256)
def username(uid):
    try: return pwd.getpwuid(uid).pw_name
    except KeyError: return str(uid)


def parse_stat(text):
    left=text.index('('); right=text.rindex(')'); fields=text[right+1:].split()
    return {'pid':int(text[:left]),'name':text[left+1:right], 'state':fields[0],
            'ppid':int(fields[1]),'ticks':int(fields[11])+int(fields[12]),
            'threads':int(fields[17]),'start':int(fields[19]),
            'memory':max(0,int(fields[21]))*os.sysconf('SC_PAGE_SIZE')}


def friendly_name(name,args):
    executable=Path(args[0]).name if args else name
    if 'chromium' in executable or executable in ('chrome','google-chrome'):
        role=next((a.split('=',1)[1] for a in args if a.startswith('--type=')),None)
        title='Chromium' if 'chromium' in executable else 'Chrome'
        if role: title+=' · '+{'gpu-process':'GPU','renderer':'web content','utility':'utility'}.get(role,role)
        if '--headless' in args: title+=' (headless)'
        return title
    if executable=='firefox':
        return 'Firefox' if name=='firefox' else 'Firefox · '+name
    if executable.startswith('qemu-system'): return 'Virtual machine · '+name
    if executable.startswith(('python','node')) and len(args)>1 and not args[1].startswith('-'):
        script=Path(args[1]); title=script.parent.name if script.name=='app.py' else script.name
        return 'SyObs' if title=='syobs' else title.replace('-',' ').title() if title else name
    return name


def read_process(pid,root=Path('/proc')):
    directory=root/str(pid)
    item=parse_stat((directory/'stat').read_text(errors='replace'))
    item['uid']=directory.stat().st_uid; item['user']=username(item['uid'])
    try: args=(directory/'cmdline').read_bytes()[:8192].decode(errors='replace').rstrip('\0').split('\0')
    except (OSError,PermissionError): args=[]
    item['command']=' '.join(args) if args and args[0] else '['+item['name']+']'
    item['label']=friendly_name(item['name'],args)
    try: item['exe']=str((directory/'exe').readlink())
    except OSError: item['exe']=''
    try:
        counters={line.split(':',1)[0]:int(line.split(':',1)[1]) for line in (directory/'io').read_text().splitlines()}
        item['io']=(counters['read_bytes'],counters['write_bytes'])
    except (OSError,ValueError,KeyError): item['io']=None
    # A process can disappear or its PID can be reused while its files are read.
    if parse_stat((directory/'stat').read_text(errors='replace'))['start']!=item['start']:
        raise ProcessLookupError('Process changed while sampling')
    return item


def snapshot(root=Path('/proc')):
    items={}
    for path in root.iterdir():
        if not path.name.isdigit(): continue
        try:
            item=read_process(int(path.name),root); items[item['pid']]=item
        except (OSError,ValueError,IndexError): continue
    return items


def metrics(current,previous,elapsed,cpus=None):
    cpus=max(1,cpus or os.cpu_count() or 1); hz=os.sysconf('SC_CLK_TCK'); rows=[]
    for pid,item in current.items():
        row=dict(item); old=previous.get(pid)
        row.update(cpu=None,core_cpu=None,read=None,write=None)
        if old and old['start']==item['start'] and elapsed>0:
            row['core_cpu']=min(cpus*100,max(0,(item['ticks']-old['ticks'])/hz/elapsed*100))
            row['cpu']=row['core_cpu']/cpus
            if item['io'] is not None and old['io'] is not None:
                row['read'],row['write']=[max(0,a-b)/elapsed for a,b in zip(item['io'],old['io'])]
        row['key']=(pid,item['start']); row['members']=[item]; row['count']=1; row['partial']=[]
        rows.append(row)
    return rows


def process_tree(rows, order, matches, collapsed=frozenset()):
    """Yield (process, branch guide, has children) for expanded paths."""
    by_pid={row['pid']:row for row in rows}
    parents={}
    for pid,row in by_pid.items():
        parent=by_pid.get(row['ppid'])
        # A missing parent or a newer process with a reused PID is not a link.
        if parent and parent['pid']!=pid and parent['start']<=row['start']:
            parents[pid]=parent['pid']
    checked=set()
    for pid in parents.copy():
        path=set()
        while pid in parents and pid not in checked:
            if pid in path:  # Non-atomic samples can disagree about ancestry.
                del parents[pid]
                break
            path.add(pid); pid=parents[pid]
        checked.update(path)
    visible=set()
    for pid,row in by_pid.items():
        if not matches(row): continue
        while pid is not None and pid not in visible:
            visible.add(pid); pid=parents.get(pid)
    children={}
    for pid in by_pid:
        if pid in visible: children.setdefault(parents.get(pid),[]).append(by_pid[pid])
    stack=[(row,'',None) for row in reversed(order(children.get(None,[])))]
    while stack:
        row,prefix,last=stack.pop()
        nested=children.get(row['pid'],[])
        branch=prefix+('\u2514\u2500' if last else '\u251c\u2500') if last is not None else ''
        yield row,branch,bool(nested)
        if not nested or (row['pid'],row['start']) in collapsed: continue
        nested=order(nested)
        continuation=prefix+('  ' if last else '\u2502 ') if last is not None else ''
        stack.extend((nested[i],continuation,i==len(nested)-1) for i in range(len(nested)-1,-1,-1))


def group_applications(rows):
    """Group same-executable parent/child trees, not unrelated app instances."""
    by_pid={row['pid']:row for row in rows}; groups={}
    for row in rows:
        parent=row; seen={row['pid']}
        while parent['ppid'] in by_pid:
            candidate=by_pid[parent['ppid']]
            if candidate['pid'] in seen or not row['exe'] or candidate['exe']!=row['exe'] or candidate['uid']!=row['uid']: break
            seen.add(candidate['pid']); parent=candidate
        groups.setdefault(parent['key'],[]).append(row)
    result=[]
    for key,children in groups.items():
        root=by_pid[key[0]]; item=dict(root)
        item['key']=('app',*key); item['count']=len(children)
        item['members']=[root['members'][0]]+[c['members'][0] for c in children if c is not root]
        item['partial']=[]
        for field in ('cpu','core_cpu','read','write'):
            # Keep known busy children visible when another child has just
            # started. Mark the sum as a lower bound rather than faking zero.
            values=[c[field] for c in children]; known=[v for v in values if v is not None]
            item[field]=sum(known) if known else None
            if known and len(known)!=len(values): item['partial'].append(field)
        if item['cpu'] is not None: item['cpu']=min(100,item['cpu'])
        item['memory']=sum(c['memory'] for c in children); item['threads']=sum(c['threads'] for c in children)
        if any(c['state']=='R' for c in children): item['state']='R'
        result.append(item)
    return result


def can_terminate(members):
    return bool(members) and all(m['uid']==os.getuid() and m['pid']>1 and m['pid']!=os.getpid() for m in members)


def terminate(members,force=False,*,pause=None):
    """Pin identities first, then signal only those processes; never escalate."""
    if not can_terminate(members): raise PermissionError('Only your own tasks can be stopped. PID 1 and SyObs itself are protected.')
    if not hasattr(os,'pidfd_open') or not hasattr(signal,'pidfd_send_signal'):
        raise RuntimeError('Safe task termination requires Linux pidfd support; no unsafe PID-only fallback is used.')
    handles=[]; exited=0; sent=0; errors=[]
    try:
        for target in members:
            try: fd=os.pidfd_open(target['pid'])
            except ProcessLookupError: exited+=1; continue
            handles.append((target['pid'],fd))
            try: actual=read_process(target['pid'])
            except (FileNotFoundError,ProcessLookupError):
                handles.pop(); os.close(fd); exited+=1; continue
            if actual['start']!=target['start'] or actual['uid']!=target['uid']:
                raise ProcessLookupError('Task identity changed. Refresh and select it again; nothing was stopped.')
        for pid,fd in handles:
            try: signal.pidfd_send_signal(fd,(signal.SIGSTOP if pause else signal.SIGCONT) if pause is not None else signal.SIGKILL if force else signal.SIGTERM); sent+=1
            except ProcessLookupError: exited+=1
            except OSError as error: errors.append(f'PID {pid}: {error}')
    finally:
        for _,fd in handles: os.close(fd)
    action=('Pause' if pause else 'Resume') if pause is not None else 'Force-stop' if force else 'End-task'
    report=f'{action} signal sent to {sent} process(es); {exited} already exited.'
    if errors: report+=' Failed: '+'; '.join(errors)
    return report+' Services may restart automatically; check the live list.'
