"""Opt-in, allowlisted desktop automations; rules run only while armed."""
from ui import *

TRIGGERS=['External display connected','External display disconnected','On battery','On AC power']
ACTIONS=['Notify','Enable nightlight','Disable nightlight']


def conditions():
    monitors=json.loads(run('hyprctl','-j','monitors'))
    external=any(not m['name'].startswith(('eDP-','LVDS-')) for m in monitors)
    supplies=list(Path('/sys/class/power_supply').glob('*/online'))
    ac=any(p.read_text().strip()=='1' for p in supplies) if supplies else None
    return [external,not external,ac is False,ac is True]


def build(w):
    path=state_dir('automation-studio')/'rules.json'; rules=load(path,[])
    armed=[False]; previous=[None]
    trigger=Gtk.DropDown.new_from_strings(TRIGGERS); action=Gtk.DropDown.new_from_strings(ACTIONS)
    w.toolbar.append(trigger); w.toolbar.append(action)
    def render():
        w.clear()
        for i,rule in enumerate(rules):
            row=w.row(TRIGGERS[rule['trigger']]+' → '+ACTIONS[rule['action']])
            def remove(i=i): rules.pop(i); save(path,rules); render()
            w.button('Remove',remove,row)
    def add():
        rules.append({'trigger':trigger.get_selected(),'action':action.get_selected()}); save(path,rules); render()
    w.button('Add rule',add)
    def toggle():
        armed[0]=not armed[0]; previous[0]=None
        arm.set_label('Disarm' if armed[0] else 'Arm rules')
        w.message.set_text('Armed: waiting for a condition transition.' if armed[0] else 'Disarmed')
    arm=w.button('Arm rules',toggle)
    def evaluate(current):
        old=previous[0]; previous[0]=current
        if not armed[0] or old is None: return
        pending=[]
        for rule in rules:
            i=rule['trigger']
            if current[i] and not old[i]:
                if rule['action']==0:
                    n=Gio.Notification.new(TRIGGERS[i]); w.get_application().send_notification(None,n)
                else:
                    # Allowlisted commands only; never execute user-provided shell text.
                    pending.append(rule['action'])
        if pending:
            def execute():
                for action in pending:
                    if action==1: run('hyprctl','hyprsunset','temperature','4500')
                    else: run('hyprctl','hyprsunset','identity')
            w.job(execute)
    def poll():
        if armed[0]: w.job(conditions,evaluate)
        return True
    timer=GLib.timeout_add_seconds(5,poll)
    w.connect('close-request',lambda _: (GLib.source_remove(timer),False)[1])
    w.label('Rules start DISARMED every launch. After arming, actions run only on false→true transitions, not on startup. Closing this window stops monitoring. No arbitrary shell commands.')
    render()

if __name__=='__main__': launch('automation-studio','Automation Studio',build)
