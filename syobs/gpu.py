"""Device-level GPU telemetry. Missing driver counters stay unavailable."""
import csv
import io
import shutil
import subprocess
import time
from pathlib import Path

_CACHE=(0,[])


def number(value,scale=1):
    try: return float(value)*scale
    except (ValueError,TypeError): return None


def pci_id(value):
    parts=value.lower().split(':')
    return ':'.join([parts[0][-4:],*parts[1:]]) if len(parts)==3 else value


def parse_nvidia(text):
    values=[]
    for fields in csv.reader(io.StringIO(text),skipinitialspace=True):
        if len(fields) not in (8,9): continue
        index=int(fields[8].strip()) if len(fields)==9 and fields[8].strip().isdigit() else None
        bus,name,usage,used,total,temp,power,fan=[x.strip() for x in fields[:8]]
        values.append(dict(id=pci_id(bus),index=index,name=name,driver='nvidia',usage=number(usage),
                           memory_used=number(used,2**20),memory_total=number(total,2**20),
                           temperature=number(temp),power=number(power),fan=number(fan),shared_used=None,error=None))
    return values


def read_number(path,scale=1):
    try: return number(path.read_text().strip(),scale)
    except OSError: return None


def scan(root=Path('/sys/class/drm')):
    devices={}; nvidia=False
    for card in sorted(root.glob('card[0-9]*')):
        if '-' in card.name: continue
        device=card/'device'
        if not device.exists(): continue
        try: vendor=(device/'vendor').read_text().strip()
        except OSError: continue
        ident=pci_id(device.resolve().name)
        try: driver=(device/'driver').resolve().name
        except OSError: driver='unknown'
        name={'0x1002':'AMD Radeon','0x10de':'NVIDIA GPU','0x8086':'Intel GPU'}.get(vendor,'GPU')+' · '+card.name
        try: name=(device/'product_name').read_text().strip() or name
        except OSError: pass
        nvidia=nvidia or vendor=='0x10de'
        sensors=list((device/'hwmon').glob('hwmon*'))
        sensor=sensors[0] if sensors else device/'missing'
        devices[ident]=dict(id=ident,name=name,driver=driver,usage=read_number(device/'gpu_busy_percent'),
                           memory_used=read_number(device/'mem_info_vram_used'),memory_total=read_number(device/'mem_info_vram_total'),
                           temperature=read_number(sensor/'temp1_input',.001),power=read_number(sensor/'power1_average',.000001),
                           shared_used=read_number(device/'mem_info_gtt_used'),fan=None,error=None)
    if nvidia:
        binary=shutil.which('nvidia-smi')
        error='nvidia-smi is not installed'
        if binary:
            try:
                result=subprocess.run([binary,'--query-gpu=pci.bus_id,name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw,fan.speed,index','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=2,check=True)
                for item in parse_nvidia(result.stdout): devices[item['id']]=item
                error=None
            except (OSError,subprocess.SubprocessError) as exc: error='NVIDIA readings unavailable: '+str(exc)
        if error:
            for item in devices.values():
                if item['driver']=='nvidia': item['error']=error
    stamp=time.monotonic()
    for item in devices.values():
        item['time']=stamp; item['wall_time']=time.time()
        if item['usage'] is None and not item['error']: item['error']='This driver does not expose a supported utilization counter.'
    return list(devices.values())


def sample():
    global _CACHE
    if time.monotonic()-_CACHE[0]>=2:
        from gpu_processes import collect
        values=scan()
        try: collect(values)
        except Exception:
            for item in values:
                item['usage_details']=('Per-application GPU attribution probe failed; device reading only.',)
                item['memory_details']=('Per-application GPU memory attribution unavailable.',)
        _CACHE=(time.monotonic(),values)
    return _CACHE[1]
