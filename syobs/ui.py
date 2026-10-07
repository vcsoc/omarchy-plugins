"""Small standalone GTK4 frontend toolkit. No cross-plugin dependencies."""
import json, os, subprocess, threading
from pathlib import Path
import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, GLib, Gdk, Gio

def run(*args):
    result = subprocess.run([str(a) for a in args], capture_output=True, text=True, timeout=30)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "Command failed")
    return result.stdout.strip()

def state_dir(name):
    path = Path(os.environ.get("XDG_DATA_HOME", Path.home()/".local/share"))/name
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    return path

def load(path, default):
    if not path.exists(): return default
    return json.loads(path.read_text())

def save(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2))
    temporary.chmod(0o600)
    temporary.replace(path)

class Window(Gtk.ApplicationWindow):
    def __init__(self, app, title):
        super().__init__(application=app, title=title, default_width=940, default_height=620)
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        for side in ("top", "bottom", "start", "end"): getattr(self.box, "set_margin_"+side)(16)
        self.set_child(self.box)
        self.label(title)
        self.toolbar = Gtk.Box(spacing=8)
        self.box.append(self.toolbar)
        self.message = Gtk.Label(xalign=0, wrap=True)
        self.box.append(self.message)
        self.rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        scroll = Gtk.ScrolledWindow(vexpand=True, hexpand=True)
        scroll.set_child(self.rows)
        self.box.append(scroll)
    def label(self, text, parent=None):
        label = Gtk.Label(label=str(text), xalign=0, wrap=True, selectable=True)
        (parent or self.box).append(label)
        return label
    def entry(self, hint, parent=None):
        entry=Gtk.Entry(placeholder_text=hint, hexpand=True)
        (parent or self.toolbar).append(entry)
        return entry
    def button(self, text, action, parent=None):
        button=Gtk.Button(label=text)
        def clicked(_):
            try: action()
            except Exception as error: self.message.set_text(str(error))
        button.connect("clicked", clicked)
        (parent or self.toolbar).append(button)
        return button
    def clear(self):
        while self.rows.get_first_child(): self.rows.remove(self.rows.get_first_child())
    def row(self, text):
        box=Gtk.Box(spacing=8)
        label=Gtk.Label(label=str(text), xalign=0, wrap=True, hexpand=True, selectable=True)
        box.append(label); self.rows.append(box)
        return box
    def job(self, function, done=None, quiet=False):
        if getattr(self, "busy", False): return
        self.busy=True
        if not quiet: self.message.set_text("Working…")
        def work():
            try: result=function(); error=None
            except Exception as exc: result=None; error=str(exc)
            def finish():
                self.busy=False
                if error or not quiet: self.message.set_text(error or "Ready")
                if not error and done:
                    try: done(result)
                    except Exception as exc: self.message.set_text(str(exc))
                return False
            GLib.idle_add(finish)
        threading.Thread(target=work, daemon=True).start()

def float_syobs(window):
    """Ask Hyprland to float our own mapped window, without a global rule."""
    import window_picker
    attempts=[0]
    def check():
        if not window.get_mapped() or attempts[0]>=15: return False
        attempts[0]+=1
        def work():
            try: found=window_picker.float_own_window()
            except (OSError, RuntimeError, subprocess.SubprocessError): found=True
            GLib.idle_add(finish,found)
        def finish(found):
            if not found and window.get_mapped(): GLib.timeout_add(250,check)
            return False
        threading.Thread(target=work,daemon=True).start()
        return False
    GLib.timeout_add(250,check)


def launch(app_id, title, build):
    app=Gtk.Application(application_id="org.omarchy.community."+app_id.replace("-", ""))
    def activate(app):
        window=app.get_active_window()
        if window: window.present(); return
        window=Window(app,title)
        try: build(window)
        except Exception as error: window.message.set_text(str(error))
        window.present()
        if app_id=='syobs': float_syobs(window)
    app.connect("activate",activate)
    app.run(None)
