"""Bounded independent polling lanes; slow device probes never block tasks."""
import threading
import time


class Sampler:
    def __init__(self,system,gpu,vms,deliver,on_sample,on_health,clock=time.monotonic):
        self.readers={'system':system,'gpu':gpu,'vms':vms}
        self.deliver=deliver; self.on_sample=on_sample; self.on_health=on_health; self.clock=clock
        self.interval=1; self.paused=False; self.closed=False; self.generation=0
        self.busy=set(); self.due={name:0 for name in self.readers}; self.last={}; self.errors={}
        self.devices={'gpu':[],'vms':[]}; self.previous=None; self.latest=None; self.forced=False
    def pause(self,value):
        self.paused=value; self.generation+=1; self.previous=None
        if not value: self.due={name:0 for name in self.readers}
    def refresh(self): self.forced=True; self.due={name:0 for name in self.readers}
    def close(self): self.closed=True; self.generation+=1
    def tick(self):
        if self.closed: return False
        now=self.clock()
        if not self.paused or self.forced:
            requested=self.forced
            system_started=False
            for name in self.readers:
                if name in self.busy or now<self.due[name]: continue
                if name=='vms' and self.latest is None: continue
                self.due[name]=now+({'gpu':2,'vms':5}.get(name,self.interval))
                self.start(name)
                if name=='system': system_started=True
            if requested and system_started: self.forced=False
        ages={name:now-stamp for name,stamp in self.last.items()}
        self.on_health(dict(paused=self.paused,busy=set(self.busy),ages=ages,errors=dict(self.errors)))
        return True
    def start(self,name):
        self.busy.add(name); generation=self.generation
        processes=self.latest['processes'] if self.latest else {}
        def work():
            try:
                result=self.readers[name](processes) if name=='vms' else self.readers[name]()
                error=None
            except Exception as exc: result=None; error=str(exc)
            def finish():
                self.busy.discard(name)
                if self.closed: return False
                if generation!=self.generation:
                    self.due[name]=0; return False
                if error:
                    self.errors[name]=error; return False
                self.errors.pop(name,None); self.last[name]=self.clock()
                if name=='system':
                    self.latest=result
                    reading={**result,'gpus':self.devices['gpu'],'vms':[
                        vm for vm in self.devices['vms'] if vm['pid'] in result['processes'] and result['processes'][vm['pid']]['start']==vm['start']]}
                    old=self.previous; self.previous=reading
                    try: self.on_sample(reading,old)
                    except Exception as exc: self.errors['system']='Display update failed: '+str(exc)
                else: self.devices[name]=result
                return False
            if not self.closed: self.deliver(finish)
        threading.Thread(target=work,name='syobs-'+name,daemon=True).start()
