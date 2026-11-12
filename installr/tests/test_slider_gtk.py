"""Optional real-widget test: INSTALLR_GTK_TESTS=1 python3 -m unittest discover -s installr/tests."""
import os
import sys
import time
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app
from ui import Gtk,GLib


@unittest.skipUnless(os.environ.get('INSTALLR_GTK_TESTS')=='1','requires a GTK display')
class SliderGtkTests(unittest.TestCase):
    def test_only_full_drag_confirms(self):
        application=Gtk.Application(application_id='org.vcsoc.installrslidertest'); application.register(None)
        confirmed=[]
        stack=app.status_pill({'installed':'/test-only'},on_uninstall=lambda:confirmed.append(True))
        window=Gtk.ApplicationWindow(application=application); window.set_child(stack); window.present()
        context=GLib.MainContext.default()
        def pump():
            deadline=time.monotonic()+.2
            while time.monotonic()<deadline:
                while context.pending(): context.iteration(False)
                time.sleep(.005)
        def walk(widget):
            yield widget
            child=widget.get_first_child()
            while child:
                yield from walk(child); child=child.get_next_sibling()
        try:
            pump(); stack.get_child_by_name('status').emit('clicked'); pump()
            self.assertEqual(stack.get_visible_child_name(),'confirm'); self.assertEqual(confirmed,[])
            handle=next(x for x in walk(stack) if isinstance(x,Gtk.Button) and x.get_label()=='›')
            handle.emit('clicked'); self.assertEqual(confirmed,[])
            controllers=handle.observe_controllers()
            drag=next(controllers.get_item(i) for i in range(controllers.get_n_items()) if isinstance(controllers.get_item(i),Gtk.GestureDrag))
            drag.emit('drag-begin',0.,0.); drag.emit('drag-update',50.,0.); drag.emit('drag-end',50.,0.)
            self.assertEqual(confirmed,[])
            drag.emit('drag-begin',0.,0.); drag.emit('drag-update',1000.,0.); drag.emit('cancel',None); drag.emit('drag-end',1000.,0.)
            self.assertEqual(confirmed,[])
            drag.emit('drag-begin',0.,0.); drag.emit('drag-update',1000.,0.); drag.emit('drag-end',1000.,0.)
            self.assertEqual(confirmed,[True]); self.assertEqual(stack.get_visible_child_name(),'status')
        finally: window.close(); pump()
