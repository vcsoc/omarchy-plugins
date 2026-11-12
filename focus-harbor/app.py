"""Local focus sessions; no hidden background tracking."""
import time
from ui import *


def build(w):
    path=state_dir('focus-harbor')/'history.json'
    history=load(path,[])
    duration=w.entry('Minutes (default 25)')
    task=w.entry('Focus task')
    clock=w.label('Ready')
    session={'end':0,'start':0,'task':''}
    def render():
        w.clear()
        for item in reversed(history[-100:]):
            w.row(time.strftime('%Y-%m-%d %H:%M',time.localtime(item['start']))+' · '+item['task']+' · '+str(item['minutes'])+' min · '+item['result'])
    def finish(result):
        if not session['end']: return
        history.append({'task':session['task'],'start':session['start'],'minutes':round((time.monotonic()-session['began'])/60,1),'result':result})
        save(path,history); session['end']=0; clock.set_text(result); render()
    def start():
        if session['end']: raise ValueError('Finish or cancel the current session first.')
        minutes=int(duration.get_text() or '25')
        if not 1<=minutes<=240: raise ValueError('Choose 1–240 minutes.')
        session.update(end=time.monotonic()+minutes*60,began=time.monotonic(),start=time.time(),task=task.get_text() or 'Focus')
    w.button('Start',start)
    w.button('Finish',lambda:finish('Finished early'))
    w.button('Cancel',lambda:finish('Cancelled'))
    def tick():
        if not w.get_visible(): return True
        if session['end']:
            seconds=max(0,int(session['end']-time.monotonic()))
            clock.set_text(f"{seconds//60:02d}:{seconds%60:02d} · {session['task']}")
            if not seconds:
                finish('Completed')
                notification=Gio.Notification.new('Focus session complete')
                notification.set_body(session['task']); w.get_application().send_notification('focus-complete',notification)
        return True
    timer=GLib.timeout_add_seconds(1,tick)
    def closing(_):
        finish('Window closed'); GLib.source_remove(timer); return False
    w.connect('close-request',closing)
    w.label('The timer runs while this window is open. Closing it records an interrupted session. No website blocking or notification changes.')
    render()

if __name__=='__main__': launch('focus-harbor','Focus Harbor',build)
