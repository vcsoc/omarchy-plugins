import sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app

class Field:
    def __init__(self,text=''): self.text=text
    def get_text(self): return self.text
    def set_text(self,text): self.text=text

class FakeWindow:
    def __init__(self): self.buttons={}; self.fields=[]
    def entry(self,hint):
        field=Field(); self.fields.append(field); return field
    def label(self,*_): return Field()
    def button(self,name,callback): self.buttons[name]=callback
    def clear(self): pass
    def row(self,*_): pass
    def connect(self,*_): pass

class SessionTests(unittest.TestCase):
    def test_invalid_duration_does_not_start_session(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(app,'state_dir',return_value=Path(directory)), patch.object(app.GLib,'timeout_add_seconds',return_value=1):
            w=FakeWindow(); app.build(w); w.fields[0].text='0'
            with self.assertRaises(ValueError): w.buttons['Start']()
            self.assertFalse((Path(directory)/'history.json').exists())
    def test_cancel_records_the_task(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(app,'state_dir',return_value=Path(directory)), patch.object(app.GLib,'timeout_add_seconds',return_value=1):
            w=FakeWindow(); app.build(w); w.fields[1].text='Writing'
            w.buttons['Start'](); w.buttons['Cancel']()
            history=app.load(Path(directory)/'history.json',[])
            self.assertEqual(history[0]['task'],'Writing')
            self.assertEqual(history[0]['result'],'Cancelled')
