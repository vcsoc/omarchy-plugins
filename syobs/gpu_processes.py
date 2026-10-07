"""Best-effort GPU contributors: DRM engine deltas and NVIDIA pmon.

Unprivileged only. Shared DRM clients are counted once. Engine-time percentages
can overlap across engines and do not sum to device utilization.
"""
import os
import re
import subprocess
import time
from pathlib import Path
import processes
from attribution import leaders, size

_PREVIOUS={}


def parse_fdinfo(text):
    fields=dict(line.split(':',1) for line in text.splitlines() if ':' in line)
    if 'drm-client-id' not in fields or 'drm-pdev' not in fields: return None
    engines={k[11:]:int(v.strip().split()[0]) for k,v in fields.items()
             if k.startswith('drm-engine-') and re.fullmatch(r'\s*\d+ ns\s*',v)}
    memory=fields.get('drm-memory-vram','').strip().split()
    return (fields['drm-pdev'].strip().lower(),fields['drm-client-id'].strip(),engines,
            int(memory[0])*1024 if len(memory)==2 and memory[0].isdigit() and memory[1]=='KiB' else None)


def parse_pmon(text):
    header=None; result=[]
    for line in text.splitlines():
        fields=line.split()
        if fields[:2]==['#','gpu'] and 'pid' in fields:
            header=fields[1:]; continue
        if not header or not fields or fields[0].startswith('#'): continue
        row=dict(zip(header,fields))
        if not row.get('gpu','').isdigit() or not row.get('pid','').isdigit(): continue
        def number(key,scale=1):
            try: return float(row[key])*scale
            except (KeyError,ValueError): return None
        result.append(dict(index=int(row['gpu']),pid=int(row['pid']),usage=number('sm'),memory=number('fb',2**20)))
    return result


def engine_rate(engines,old,elapsed):
    if not old or elapsed<=0 or elapsed>10: return None
    pairs=[(v,old[k]) for k,v in engines.items() if k in old]
    if not pairs or any(a<b for a,b in pairs): return None
    return sum(a-b for a,b in pairs)/elapsed/1e9*100


def collect(devices,root=Path('/proc')):
    global _PREVIOUS
    started=time.monotonic(); snapshot=processes.snapshot(root)
    groups=processes.group_applications(processes.metrics(snapshot,{},0))
    owners={member['pid']:group for group in groups for member in group['members']}
    records={}; current={}; seen=set(); inspected=0; intervals={}
    def add(ident,pid,usage,memory):
        group=owners.get(pid)
        if not group: return
        key=(ident,group['key'])
        item=records.setdefault(key,dict(pid=group['pid'],label=group['label'],members=group['members'],usage=None,memory=None))
        for field,value in (('usage',usage),('memory',memory)):
            if value is not None: item[field]=(item[field] or 0)+value
    def unchanged(pid):
        try: return processes.parse_stat((root/str(pid)/'stat').read_text())['start']==snapshot[pid]['start']
        except (OSError,ValueError,IndexError,KeyError): return False
    # Read only accessible DRM descriptors, bounded even with pathological fd counts.
    supported={d['id'] for d in devices if d['driver']!='nvidia'}
    for pid in sorted(snapshot):
        if not supported: break
        if inspected>=50000: break
        pending=[]
        try:
            with os.scandir(root/str(pid)/'fd') as fds:
                for index,fd in enumerate(fds):
                    if index>=2048 or inspected>=50000: break
                    inspected+=1
                    try:
                        if not os.readlink(fd.path).startswith('/dev/dri/'): continue
                        parsed=parse_fdinfo((root/str(pid)/'fdinfo'/fd.name).read_text())
                        if parsed and parsed[0] in supported: pending.append(parsed)
                    except (OSError,ValueError): continue
        except OSError: continue
        if not unchanged(pid): continue
        for ident,client,engines,memory in pending:
            key=(ident,client)
            if key in seen: continue
            seen.add(key)
            previous=_PREVIOUS.get(key)
            identity=(pid,snapshot[pid]['start'])
            usage=engine_rate(engines,previous[1],started-previous[0]) if previous and previous[2]==identity else None
            if usage is not None: intervals[ident]=started-previous[0]
            current[key]=(started,engines,identity)
            add(ident,pid,usage,memory)
    _PREVIOUS=current
    nvidia={d.get('index'):d['id'] for d in devices if d['driver']=='nvidia' and d.get('index') is not None}
    nvidia_error=''
    if nvidia:
        try:
            result=subprocess.run(['nvidia-smi','pmon','-c','1','-s','um'],capture_output=True,text=True,timeout=2,check=True)
            for row in parse_pmon(result.stdout):
                if row['index'] in nvidia and unchanged(row['pid']):
                    add(nvidia[row['index']],row['pid'],row['usage'],row['memory'])
        except (OSError,subprocess.SubprocessError): nvidia_error='NVIDIA per-process probe unavailable or timed out.'
    wall=time.time()
    for device in devices:
        rows=[value for (ident,_),value in records.items() if ident==device['id']]
        from attribution import contributor_ids
        device['usage_contributors']=contributor_ids(rows,'usage')
        device['memory_contributors']=contributor_ids(rows,'memory')
        vendor=device['driver']=='nvidia'
        metric='SM busy' if vendor else 'engine-time'
        usage=leaders(rows,'usage',lambda v:f'{v:.1f}% {metric}')
        memory=leaders(rows,'memory',size)
        known=any(r['usage'] is not None for r in rows)
        note=('NVIDIA pmon interval; graphics-process counters may be unsupported.' if vendor else
              'DRM interval engine-time; parallel engines may exceed 100%. Shared clients counted once.')
        device['usage_details']=(('Top observed GPU contributors:',*usage) if usage else
                                 ('No positive observed per-process activity.' if known else 'Per-application GPU utilization unavailable for this sample.',))
        device['usage_details']+= (note,'Partial, accessible processes only; not additive to device utilization or proof of a single cause.')
        if device['id'] in intervals:
            device['usage_details']+=(f"Engine counters cover the preceding {intervals[device['id']]:.2f} s.",)
        if vendor and nvidia_error: device['usage_details']+=(nvidia_error,)
        device['memory_details']=('Largest observed VRAM owners:',*(memory or ('Per-application VRAM counters unavailable or zero.',)),
                                  'VRAM ownership is not GPU execution load. Driver reservations and inaccessible processes may be missing.')
        device['attribution_wall']=wall
        device['usage_details']+=(f'Attribution probe spans {time.monotonic()-started:.2f} s; device and process counters are not atomic.',)
    return devices
