"""Scoped Hyprland placement and opt-in drag-release window targeting.

A temporary, non-consuming mouse-release binding observes where a held drag
ends. A separate watchdog removes it if SyObs exits unexpectedly. Window PIDs
are hints for task-list selection, never process action targets.
"""
import json
import os
from pathlib import Path
import re
import shlex
import socket
import subprocess
import sys
import tempfile
import threading
import time

ADDRESS = re.compile(r'0x[0-9a-fA-F]+\Z')
BIND_KEY = 'mouse:272'
DESCRIPTION = 'SyObs target release '


def query(name):
    try:
        result = subprocess.run(['hyprctl', '-j', name], capture_output=True,
                                text=True, timeout=2, check=True)
        return json.loads(result.stdout)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        raise RuntimeError('Hyprland window lookup is unavailable: '+str(error)) from error


def syobs_client(clients, pid=None):
    pid = os.getpid() if pid is None else pid
    return next((item for item in clients if item.get('pid') == pid
                 and item.get('class') == 'org.omarchy.community.syobs'
                 and ADDRESS.fullmatch(str(item.get('address', '')))), None)


def float_own_window():
    """Float only this SyObs instance, not whichever window happens to be focused."""
    client = syobs_client(query('clients'))
    if not client: return False  # compositor may not have mapped it yet
    if not client.get('floating'):
        # Even if a Hyprland version ignores the dispatcher window argument,
        # never risk floating a different currently focused window.
        active = active_window()
        if not active or active['address'] != client['address']: return False
        command="hl.dsp.window.float({ action = 'float', window = 'address:"+client['address']+"' })"
        subprocess.run(['hyprctl', 'dispatch', command], capture_output=True,
                       text=True, timeout=2, check=True)
    return True


def active_window():
    item = query('activewindow')
    if not isinstance(item, dict) or not ADDRESS.fullmatch(str(item.get('address', ''))):
        return None
    return item


def matching_row(rows, pid):
    """Find a visible list row containing the exact compositor-reported PID."""
    if type(pid) is not int or pid <= 1: return None
    return next((index for index, row in enumerate(rows)
                 if any(member['pid'] == pid for member in row.payload['members'])), None)


def window_at_pointer():
    """Find the client at the cursor, even when a GTK pointer grab holds focus.

    Native Wayland popups are usually not separate Hyprland clients; when the
    pointer is outside known client rectangles, use their focused owner only
    if it is another application, never SyObs itself.
    """
    cursor=query('cursorpos')
    if not isinstance(cursor,dict) or type(cursor.get('x')) is not int or type(cursor.get('y')) is not int:
        return None
    x,y=cursor['x'],cursor['y']
    clients=query('clients')
    if not isinstance(clients,list): return None
    candidates=[]
    for item in clients:
        if not isinstance(item,dict) or item.get('mapped') is not True or item.get('hidden') or item.get('visible') is False:
            continue
        point,size=item.get('at'),item.get('size')
        if (not isinstance(point,list) or not isinstance(size,list) or len(point)!=2 or len(size)!=2
                or not all(type(value) in (int,float) for value in point+size)
                or size[0]<=0 or size[1]<=0): continue
        if point[0]<=x<point[0]+size[0] and point[1]<=y<point[1]+size[1]:
            candidates.append(item)
    if candidates:
        # Hyprland's focus history counts the recently raised window as 0.
        candidates.sort(key=lambda item: item.get('focusHistoryID') if type(item.get('focusHistoryID')) is int and item['focusHistoryID']>=0 else 1000000)
        item=candidates[0]
    else:
        item=active_window()
        if not item or item.get('pid')==os.getpid(): return None
        if not any(c.get('address')==item['address'] for c in clients): return None
    if not isinstance(item,dict) or type(item.get('pid')) is not int or item['pid']<=1:
        return None
    return item if ADDRESS.fullmatch(str(item.get('address',''))) else None


def plain_click_binds():
    return [item for item in query('binds') if item.get('key') == BIND_KEY
            and item.get('modmask') == 0 and not item.get('submap')]


def remove_own_bind(token):
    """Never unbind if the slot was changed or another binding was added."""
    try:
        binds=plain_click_binds()
        if len(binds)==1 and binds[0].get('description')==DESCRIPTION+token:
            subprocess.run(['hyprctl','eval',f'hl.unbind("{BIND_KEY}")'],
                           capture_output=True,text=True,timeout=2,check=True)
            return True
    except (OSError,RuntimeError,subprocess.SubprocessError): pass
    return False


class DragWatcher:
    def __init__(self, on_click):
        self.on_click=on_click
        self.socket=None
        self.directory=None
        self.token=None
        self.cancelled=threading.Event()

    def start(self):
        if self.token: raise RuntimeError('Window picker is already active')
        if plain_click_binds():
            raise RuntimeError('A plain left-click binding is already in use; picker did not override it.')
        runtime=os.environ.get('XDG_RUNTIME_DIR',f'/run/user/{os.getuid()}')
        directory=Path(tempfile.mkdtemp(prefix='syobs-target-',dir=runtime))
        sock=socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM)
        try:
            path=directory/'click.sock'; sock.bind(str(path)); os.chmod(path,0o600)
            token=directory.name
            command=' '.join(shlex.quote(arg) for arg in (sys.executable,str(Path(__file__).resolve()),'sendrelease',str(path)))
            expression=f'hl.bind("{BIND_KEY}", hl.dsp.exec_cmd({json.dumps(command)}), '
            expression+=f'{{ release = true, non_consuming = true, ignore_mods = true, description = {json.dumps(DESCRIPTION+token)} }})'
            subprocess.run(['hyprctl','eval',expression],capture_output=True,text=True,timeout=2,check=True)
            if not any(b.get('description')==DESCRIPTION+token for b in plain_click_binds()):
                raise RuntimeError('Hyprland did not activate the click watcher')
            self.socket=sock; self.directory=directory; self.token=token
            # A detached watchdog cleans up even if GTK crashes while armed.
            subprocess.Popen([sys.executable,str(Path(__file__).resolve()),'watchdog',token],
                             stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL,start_new_session=True)
        except Exception:
            remove_own_bind(directory.name)
            sock.close(); path.unlink(missing_ok=True); directory.rmdir()
            raise
        sock.settimeout(0.5)
        threading.Thread(target=self._listen,daemon=True).start()

    def _listen(self):
        while not self.cancelled.is_set():
            try: data=self.socket.recv(8192)
            except socket.timeout: continue
            except OSError: return
            if data.startswith(b'release:') and not self.cancelled.is_set():
                try: item=json.loads(data[8:])
                except ValueError: item=None
                self.on_click(item if isinstance(item,dict) and ADDRESS.fullmatch(str(item.get('address',''))) else None)
                return

    def stop(self):
        self.cancelled.set()
        if self.token: remove_own_bind(self.token)
        if self.socket: self.socket.close(); self.socket=None
        if self.directory:
            (self.directory/'click.sock').unlink(missing_ok=True)
            self.directory.rmdir(); self.directory=None
        self.token=None


def send_release(path):
    # A Wayland implicit grab can keep SyObs focused throughout the drag.
    # Hit-test the compositor's cursor position rather than relying on focus.
    try: item=window_at_pointer()
    except RuntimeError: item=None
    with socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM) as sock:
        sock.sendto(b'release:'+json.dumps(item).encode()[:8000],path)


if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='sendrelease':
        try: send_release(sys.argv[2])
        except OSError: pass  # picker already closed; never interfere with the release
    elif len(sys.argv)==3 and sys.argv[1]=='watchdog':
        time.sleep(23)
        remove_own_bind(sys.argv[2])
    else: sys.exit(2)
