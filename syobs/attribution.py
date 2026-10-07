"""Bounded historical explanations. Contributors are evidence, not proof of cause."""
import datetime
import math


def clean(value):
    return ' '.join(str(value).split())[:90]


def size(value):
    for unit in ('B','KiB','MiB','GiB','TiB'):
        if abs(value)<1024: return f'{value:.1f} {unit}'
        value/=1024
    return f'{value:.1f} PiB'


def leaders(rows,field,formatter,limit=5):
    known=[r for r in rows if r.get(field) is not None and r[field]>0]
    known.sort(key=lambda r:r[field],reverse=True)
    return tuple(f"{clean(r.get('label',r.get('name','Unknown')))} · PID {r['pid']}: "
                 + ('≥ ' if field in r.get('partial',[]) else '')+formatter(r[field])
                 for r in known[:limit])


def contributor_ids(rows,field,limit=5):
    """Recorded PID/start identities, never labels or recycled PIDs."""
    ranked=sorted((r for r in rows if (r.get(field) or 0)>0),key=lambda r:r[field],reverse=True)[:limit]
    return frozenset((m['pid'],m['start']) for r in ranked for m in r.get('members',[r]) if 'start' in m)


def system_details(groups,elapsed):
    interval=f'Over the preceding {elapsed:.2f} s.' if elapsed>0 else 'First sample; interval rates unavailable.'
    cpu=leaders(groups,'cpu',lambda v:f'{v:.2f}% CPU')
    memory=leaders(groups,'memory',size)
    read=leaders(groups,'read',lambda v:size(v)+'/s')
    write=leaders(groups,'write',lambda v:size(v)+'/s')
    return {
        'cpu': (interval,'Top observed CPU contributors (100% = all cores):',*cpu,
                'Sampled contributors, not proof of a single cause. Short-lived/inaccessible tasks and kernel work may be missing.'),
        'memory': ('Largest resident application groups:',*memory,
                   'RSS is current occupancy, not allocation activity; shared pages may be counted twice. System memory includes caches/kernel; per-app swap attribution unavailable.'),
        'disk': (interval,'Top application reads:',*(read or ('No positive readable counters.',)),
                 'Top application writes:',*(write or ('No positive readable counters.',)),
                 'Process I/O and physical disk activity can differ due to caching, writeback and permissions.'),
        'network': ('Per-application network attribution unavailable. These are interface totals; no packet or eBPF tracing is enabled.',),
        'temperature': ('Concurrent CPU contributors (correlation only):',*cpu,
                        'Sensor temperature lags activity. A thermal peak cannot be assigned to an application from these counters.'),
        'load': ('Concurrent CPU contributors (correlation only):',*cpu,
                 'Load averages include runnable and uninterruptible tasks over 1/5/15 minutes. Current CPU contributors do not identify the cause of past load.'),
    }


def tooltip(wall,label,details):
    stamp=datetime.datetime.fromtimestamp(wall).astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')
    return '\n'.join((stamp,clean(label),*details))


def nearest(points,x,width,seconds,end):
    """Same x transform as Chart.draw; don't attribute empty/pause gaps."""
    left,right=56,width-8
    if right<=left or x<left or x>right: return None
    target=end-seconds+(x-left)/(right-left)*seconds
    visible=[p for p in points if end-seconds<=p[0]<=end]
    if not visible: return None
    index=min(range(len(visible)),key=lambda i:abs(visible[i][0]-target))
    point=visible[index]
    gaps=[abs(point[0]-visible[i][0]) for i in (index-1,index+1) if 0<=i<len(visible) and visible[i][0]!=point[0]]
    tolerance=min(3.0,max(.6,min(gaps)*.6 if gaps else .6))
    if abs(point[0]-target)>tolerance or not any(v is not None and math.isfinite(v) for v in point[1]): return None
    return point
