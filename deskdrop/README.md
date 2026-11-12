# DeskDrop

A local shelf for files, links, and text.

Independent Omarchy plugin, initial release **0.1.0**. Uses a standalone GTK4 application launched from an Omarchy bar widget; it does not depend on other plugins in this repository.

## Install

```bash
cd deskdrop
./install.sh
```

Requires Omarchy with third-party plugins, Python 3.11+, `python-gobject` and `gtk4`.
Additional requirements: wl-clipboard (Paste button).
The installer checks GTK and validates the manifest. It does not install system packages or alter Hyprland bindings. The tools required by individual actions must already be installed; missing tools are reported in the UI.

## Use

Click **DeskDrop** in the bar, or run:

```bash
omarchy-shell shell toggle deskdrop '{}'
# Also usable without installing the shell integration:
python3 app.py
```

Add text manually, paste the text clipboard, or drop files/text into the window. Copy, open local files, drag rows into compatible applications, and remove shelf entries. Up to 200 entries are retained.

## Storage and privacy

Storage: shelf.json.
Persistent plugin data, when used, lives under `$XDG_DATA_HOME/deskdrop/` (default `~/.local/share/deskdrop/`). These plugins do not upload user data. Screenshots, clipboard text, and session names may contain private information.
GTK application IDs prevent duplicate windows. Close the application to stop timers/monitoring; disabling the bar plugin does not close an already-running application.

## Limitations

Only file references are stored: moving/deleting a source file breaks the reference. Removing a shelf entry does not delete the original file. Rich HTML, image clipboard content, and remote file URLs are not supported.

## Remove

Close the application, then run `./uninstall.sh`. Data is retained. Remove the plugin's data directory separately if desired.

## Development

```bash
python3 -m unittest discover -s tests -v
omarchy plugin validate .
```

`ui.py` is an independently vendored GTK helper; no sibling plugin imports are required. Commands use argument lists, not shell interpolation.
