"""A local shelf of text and file references, with drag-and-drop."""
from ui import *


def is_file(text):
    try: return Path(text).is_file()
    except (OSError, ValueError): return False


def build(w):
    path=state_dir('deskdrop')/'shelf.json'
    items=load(path, [])
    entry=w.entry('Text, link, or file path')
    def add(text):
        text=text.strip()
        if text:
            items.insert(0, text); del items[200:]; save(path,items); render()
    def render():
        w.clear()
        for i,text in enumerate(items):
            row=w.row(text[:500])
            w.button('Copy', lambda text=text: w.get_clipboard().set(text),row)
            if is_file(text):
                w.button('Open',lambda text=text: Gio.AppInfo.launch_default_for_uri(Path(text).resolve().as_uri(),None),row)
            def remove(i=i):
                items.pop(i); save(path,items); render()
            w.button('Remove',remove,row)
            drag=Gtk.DragSource(actions=Gdk.DragAction.COPY)
            def prepare(source,x,y,text=text):
                if is_file(text):
                    return Gdk.ContentProvider.new_for_value(Gdk.FileList.new_from_list([Gio.File.new_for_path(str(Path(text).resolve()))]))
                return Gdk.ContentProvider.new_for_value(text)
            drag.connect('prepare',prepare); row.add_controller(drag)
    w.button('Add', lambda: (add(entry.get_text()),entry.set_text('')))
    w.button('Paste',lambda: w.job(lambda: run('wl-paste','--no-newline'),add))
    target=Gtk.DropTarget.new(str,Gdk.DragAction.COPY)
    target.connect('drop', lambda _,value,x,y: (add(value),True)[1]); w.box.add_controller(target)
    files=Gtk.DropTarget.new(Gdk.FileList,Gdk.DragAction.COPY)
    def drop_files(_,value,x,y):
        for file in value.get_files():
            if file.get_path(): add(file.get_path())
        return True
    files.connect('drop',drop_files); w.box.add_controller(files)
    w.label('Drop files or text here. Drag shelf rows into other applications. Files stay in their original locations.')
    render()

if __name__=='__main__': launch('deskdrop','DeskDrop',build)
