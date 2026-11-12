"""Monitor/workspace overview using Hyprland's Lua dispatch API."""
from ui import *


def lua_string(value):
    # Addresses/workspace IDs come from compositor JSON, never window titles.
    return json.dumps(str(value),ensure_ascii=False)


def snapshot():
    return [json.loads(run('hyprctl','-j',kind)) for kind in ('monitors','workspaces','clients')]


def build(w):
    def refresh(): w.job(snapshot,render)
    def dispatch(code): w.job(lambda:run('hyprctl','dispatch',code),lambda _:refresh())
    def render(data):
        monitors,workspaces,clients=data; w.clear()
        for monitor in monitors:
            w.label(monitor['name']+' · '+monitor.get('description',''),w.rows)
            for workspace in sorted((x for x in workspaces if x['monitor']==monitor['name']),key=lambda x:x['id']):
                row=w.row('Workspace '+workspace['name']+' · '+str(workspace['windows'])+' apps')
                w.button('Go',lambda ws=workspace:dispatch('hl.dsp.focus({workspace='+lua_string(ws['name'])+'})'),row)
                for client in [x for x in clients if x['workspace']['id']==workspace['id']]:
                    row=w.row('    '+client['class']+' — '+client['title'][:120])
                    target=lua_string('address:'+client['address'])
                    w.button('Focus',lambda target=target:dispatch('hl.dsp.focus({window='+target+'})'),row)
                    choices=Gtk.DropDown.new_from_strings([x['name'] for x in workspaces]); row.append(choices)
                    def move(target=target,choices=choices):
                        i=choices.get_selected()
                        if i<len(workspaces): dispatch('hl.dsp.window.move({window='+target+',workspace='+lua_string(workspaces[i]['name'])+',follow=false})')
                    w.button('Move to workspace',move,row)
    w.button('Refresh',refresh)
    w.label('Select Go to switch workspaces. Focus or move individual apps across monitor workspaces. This overview uses titles, not live screen thumbnails.')
    refresh()

if __name__=='__main__': launch('screen-atlas','Screen Atlas',build)
