"""Per-application PipeWire/PulseAudio output routing."""
from ui import *


def snapshot():
    return json.loads(run('pactl','-f','json','list','sinks')),json.loads(run('pactl','-f','json','list','sink-inputs'))


def build(w):
    def refresh(): w.job(snapshot,render)
    def change(*args): w.job(lambda:run('pactl',*args),lambda _:refresh())
    def render(data):
        sinks,streams=data; w.clear()
        w.label('Outputs',w.rows)
        for sink in sinks:
            row=w.row(sink.get('description',sink['name']))
            w.button('Make default',lambda sink=sink:change('set-default-sink',sink['name']),row)
        w.label('Playing applications',w.rows)
        for stream in streams:
            props=stream.get('properties',{})
            row=w.row(props.get('application.name',stream.get('name','Audio stream')))
            names=[s.get('description',s['name']) for s in sinks]
            choices=Gtk.DropDown.new_from_strings(names)
            selected=next((i for i,s in enumerate(sinks) if s['index']==stream['sink']),0)
            choices.set_selected(selected); row.append(choices)
            def move(drop,_,stream=stream):
                i=drop.get_selected()
                if i<len(sinks): change('move-sink-input',str(stream['index']),sinks[i]['name'])
            choices.connect('notify::selected',move)
            w.button('Unmute' if stream.get('mute') else 'Mute',lambda stream=stream:change('set-sink-input-mute',str(stream['index']),'toggle'),row)
            scale=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,0,100,1)
            scale.set_size_request(160,-1)
            channels=list(stream.get('volume',{}).values())
            volume=int(channels[0].get('value_percent','100%').rstrip('%')) if channels else 100
            scale.set_value(min(100,volume)); row.append(scale)
            w.button('Set volume',lambda stream=stream,scale=scale:change('set-sink-input-volume',str(stream['index']),str(round(scale.get_value()))+'%'),row)
        if not streams: w.row('No active playback streams. Start audio in an application, then Refresh.')
    w.button('Refresh',refresh)
    w.label('Route each playing app to a different output. Volume is capped at 100%. Changes affect live streams; restart behavior is controlled by PipeWire.')
    refresh()

if __name__=='__main__': launch('sound-routes','Sound Routes',build)
