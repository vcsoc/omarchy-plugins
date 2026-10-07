"""SyObs: local task management and live Linux telemetry."""
import time
import math
import os
from collections import deque
# A low-frame-rate operator UI does not need a GPU rendering context. This
# saves driver allocations; an explicit user GSK_RENDERER still takes priority.
os.environ.setdefault('GSK_RENDERER','cairo')
from ui import *
import processes
import gpu
import vms
import attribution
import gi
gi.require_foreign('cairo')

COLORS=[(0.38,0.77,1.0),(0.82,0.56,1.0),(0.40,0.89,0.67)]


def sample(include_devices=True):
    processors={}
    for line in Path('/proc/stat').read_text().splitlines():
        fields=line.split()
        if fields and fields[0].startswith('cpu'):
            processors[fields[0]]=[int(x) for x in fields[1:9]]
    memory={line.split(':')[0]:int(line.split()[1])*1024 for line in Path('/proc/meminfo').read_text().splitlines()}
    network={}
    for line in Path('/proc/net/dev').read_text().splitlines()[2:]:
        name,values=line.split(':'); values=values.split(); network[name.strip()]=(int(values[0]),int(values[8]))
    temps=[]
    for path in Path('/sys/class/thermal').glob('thermal_zone*/temp'):
        try: temps.append((path.parent.joinpath('type').read_text().strip(),int(path.read_text())/1000))
        except (OSError,ValueError): pass
    for path in Path('/sys/class/hwmon').glob('hwmon*/temp*_input'):
        try:
            chip=(path.parent/'name').read_text().strip()
            label=path.with_name(path.name.replace('_input','_label'))
            name=chip+' · '+(label.read_text().strip() if label.exists() else path.stem.replace('_input',''))
            temp=int(path.read_text())/1000
            if -20<=temp<=150: temps.append((name,temp))
        except (OSError,ValueError): pass
    disks={}
    for line in Path('/proc/diskstats').read_text().splitlines():
        fields=line.split(); name=fields[2]
        if (Path('/sys/block')/name).exists() and not name.startswith(('loop','ram','dm-','md','zram')):
            disks[name]=(int(fields[5])*512,int(fields[9])*512)
    reading={'time':time.monotonic(),'wall_time':time.time(),'cpu':processors['cpu'],'processors':processors,
             'memory':memory,'network':network,'temps':temps,'disks':disks,
             'load':[float(x) for x in Path('/proc/loadavg').read_text().split()[:3]],
             'uptime':float(Path('/proc/uptime').read_text().split()[0]),'processes':processes.snapshot()}
    if include_devices:
        reading['gpus']=gpu.sample(); reading['vms']=vms.sample(reading['processes'])
    return reading


def cpu_percent(current,old):
    total=sum(current)-sum(old); idle=sum(current[3:5])-sum(old[3:5])
    return max(0,min(100,100*(1-idle/total))) if total>0 else None


def transfer_rates(current,old,dt,exclude=()):
    values=[0.,0.]
    if dt<=0: return values
    for name,pair in current.items():
        if name not in old or name in exclude: continue
        for i in range(2): values[i]+=max(0,pair[i]-old[name][i])/dt
    return values


def human_bytes(value):
    for unit in ('B','KiB','MiB','GiB','TiB'):
        if abs(value)<1024: return f'{value:.1f} {unit}'
        value/=1024
    return f'{value:.1f} PiB'


class Chart(Gtk.Box):
    def __init__(self,title,legend,ceiling=None,formatter=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,spacing=6,hexpand=True)
        self.add_css_class('syobs-card'); self.points=deque(maxlen=1200); self.seconds=120; self.ceiling=ceiling
        self.formatter=formatter or (lambda n:f'{n:.0f}')
        self.contributors={}; self.on_contributors=lambda ids:None
        self.annotations={}; self.draw_end=time.monotonic(); self.hover=None; self.hover_stamp=None
        header=Gtk.Box(spacing=10); self.append(header)
        heading=Gtk.Label(label=title,xalign=0,hexpand=True); heading.add_css_class('syobs-heading'); header.append(heading)
        self.value=Gtk.Label(label='Sampling…',xalign=1); self.value.add_css_class('syobs-value'); header.append(self.value)
        self.legend=Gtk.Label(xalign=0); legend=GLib.markup_escape_text(legend)
        for name,color in [('Blue','#61c4ff'),('Purple','#d18fff'),('Green','#66e3ab')]:
            legend=legend.replace(name+' ·',f'<span foreground="{color}">●</span>')
        self.legend.set_markup(legend); self.legend.add_css_class('syobs-muted'); self.append(self.legend)
        self.area=Gtk.DrawingArea(hexpand=True); self.area.set_content_height(135)
        self.area.set_draw_func(self.draw); self.append(self.area)
        self.area.set_has_tooltip(True); self.area.connect('query-tooltip',self.query_tooltip)
        motion=Gtk.EventControllerMotion()
        motion.connect('motion',self.on_motion); motion.connect('leave',self.on_leave)
        self.area.add_controller(motion)
    def on_motion(self,controller,x,y):
        self.hover=(x,y); self.area.queue_draw()
    def on_leave(self,*_):
        self.hover=None; self.on_contributors(frozenset()); self.area.queue_draw()
    def clear(self):
        self.points.clear(); self.annotations.clear(); self.contributors.clear(); self.on_contributors(frozenset()); self.area.queue_draw()
    def push(self,stamp,values,label,details=(),wall=None,contributors=()):
        if len(self.points)==self.points.maxlen:
            oldest=self.points[0][0]; self.annotations.pop(oldest,None); self.contributors.pop(oldest,None)
        self.contributors[stamp]=frozenset(contributors)
        self.points.append((stamp,tuple(values)))
        wall=wall if wall is not None else time.time()-(time.monotonic()-stamp)
        self.annotations[stamp]=attribution.tooltip(wall,label,tuple(details))
        self.value.set_text(label); self.area.queue_draw()
    def query_tooltip(self,area,x,y,keyboard,tooltip):
        if keyboard:
            point=self.points[-1] if self.points else None
        else:
            if y<8 or y>area.get_height()-22: return False
            point=attribution.nearest(self.points,x,area.get_width(),self.seconds,self.draw_end)
        text=self.annotations.get(point[0]) if point else None
        if not text: return False
        tooltip.set_text(text)
        return True
    def draw(self,area,cr,width,height):
        left,top,right,bottom=56,8,width-8,height-22
        if right<=left: return
        now=time.monotonic(); self.draw_end=now; points=[p for p in self.points if p[0]>=now-self.seconds]
        maximum=self.ceiling or max([1.]+[v for _,vs in points for v in vs if v is not None])*1.15
        cr.select_font_face('Sans'); cr.set_font_size(10)
        for fraction in (0,.5,1):
            y=bottom-(bottom-top)*fraction
            cr.set_source_rgba(.6,.68,.8,.15); cr.set_line_width(1)
            cr.move_to(left,y); cr.line_to(right,y); cr.stroke()
            cr.set_source_rgb(.60,.66,.76); cr.move_to(0,y+3); cr.show_text(self.formatter(maximum*fraction))
        for i,color in enumerate(COLORS):
            cr.set_source_rgb(*color); cr.set_line_width(2); active=False; last_stamp=None
            for stamp,values in points:
                value=values[i] if i<len(values) else None
                if value is None:
                    if active: cr.stroke()
                    active=False; continue
                x=left+(stamp-(now-self.seconds))/self.seconds*(right-left)
                y=bottom-max(0,min(1,value/maximum))*(bottom-top)
                if not active or last_stamp is not None and stamp-last_stamp>12:
                    if active: cr.stroke()
                    cr.move_to(x,y); active=True
                else: cr.line_to(x,y)
                last_stamp=stamp
            if active: cr.stroke(); cr.arc(x,y,2.5,0,2*math.pi); cr.fill()
        if self.hover and top<=self.hover[1]<=bottom:
            point=attribution.nearest(points,self.hover[0],width,self.seconds,now)
            stamp=point[0] if point else None
            if stamp!=self.hover_stamp:
                self.hover_stamp=stamp
                GLib.idle_add(lambda:(area.trigger_tooltip_query(),False)[1])
            if point:
                hx=left+(point[0]-(now-self.seconds))/self.seconds*(right-left)
                cr.set_source_rgba(.9,.94,1,.6); cr.set_line_width(1)
                cr.move_to(hx,top); cr.line_to(hx,bottom); cr.stroke()
        if self.hover:
            point=attribution.nearest(points,self.hover[0],width,self.seconds,now) if top<=self.hover[1]<=bottom else None
            self.on_contributors(self.contributors.get(point[0],frozenset()) if point else frozenset())
        cr.set_source_rgb(.60,.66,.76)
        cr.move_to(left,height-3); cr.show_text(f'-{self.seconds//60} min')
        cr.move_to(right-24,height-3); cr.show_text('now')


def build(w):
    from dashboard import build_dashboard
    build_dashboard(w,sample,Chart,cpu_percent,transfer_rates,human_bytes)

if __name__=='__main__': launch('syobs','SyObs',build)
