"""Manually captured screenshots with local OCR search."""
import uuid
from ui import *


def build(w):
    directory=state_dir('recall-lens'); path=directory/'index.json'; items=load(path,[])
    query=w.entry('Search screenshot text')
    def render(*_):
        w.clear(); needle=query.get_text().casefold()
        for item in reversed(items):
            if needle not in item['text'].casefold(): continue
            row=w.row(item['name']+'\n'+item['text'][:350])
            w.button('Open image',lambda item=item:Gio.AppInfo.launch_default_for_uri((directory/item['name']).as_uri(),None),row)
            def delete(item=item):
                (directory/item['name']).unlink(missing_ok=True); items.remove(item); save(path,items); render()
            w.button('Delete',delete,row)
    def capture():
        name=uuid.uuid4().hex+'.png'; image=directory/name
        w.set_visible(False)
        def start():
            def work():
                run('grim',image); image.chmod(0o600)
                try: text=run('tesseract',image,'stdout')
                except Exception:
                    image.unlink(missing_ok=True); raise
                return {'name':name,'text':text}
            def done(item):
                items.append(item); save(path,items); render()
            w.job(work,done)
            def reveal():
                if w.busy: return True
                w.present(); return False
            GLib.timeout_add(100,reveal)
            return False
        GLib.timeout_add(350,start)
    w.button('Capture + OCR',capture)
    query.connect('changed',render)
    w.label('Manual full-desktop capture only. OCR runs locally; images and extracted text may contain sensitive information. Delete removes both from this library. No automatic capture or cloud upload.')
    render()

if __name__=='__main__': launch('recall-lens','Recall Lens',build)
