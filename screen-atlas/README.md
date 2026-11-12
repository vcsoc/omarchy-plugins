# Screen Atlas

An overview of monitors, workspaces, and applications.

Independent Omarchy plugin, initial release **0.1.0**. Uses a standalone GTK4 application launched from an Omarchy bar widget; it does not depend on other plugins in this repository.

## Install

```bash
cd screen-atlas
./install.sh
```

Requires Omarchy with third-party plugins, Python 3.11+, `python-gobject` and `gtk4`.
Additional requirements: Hyprland with Lua dispatch API (current Omarchy).
The installer checks GTK and validates the manifest. It does not install system packages or alter Hyprland bindings. The tools required by individual actions must already be installed; missing tools are reported in the UI.

## Use

Click **Screen Atlas** in the bar, or run:

```bash
omarchy-shell shell toggle screen-atlas '{}'
# Also usable without installing the shell integration:
python3 app.py
```

Refresh, Go to a workspace, Focus an application, or select a destination workspace and Move. Only the selected window is moved.

## Storage and privacy

Storage: No persistent data..
Persistent plugin data, when used, lives under `$XDG_DATA_HOME/screen-atlas/` (default `~/.local/share/screen-atlas/`). These plugins do not upload user data. Screenshots, clipboard text, and session names may contain private information.
GTK application IDs prevent duplicate windows. Close the application to stop timers/monitoring; disabling the bar plugin does not close an already-running application.

## Limitations

This initial release uses title lists, not live thumbnails or drag-to-move previews. Existing workspaces are available as destinations. Window titles are only displayed, never executed.

## Remove

Close the application, then run `./uninstall.sh`. Data is retained. Remove the plugin's data directory separately if desired.

## Development

```bash
python3 -m unittest discover -s tests -v
omarchy plugin validate .
```

`ui.py` is an independently vendored GTK helper; no sibling plugin imports are required. Commands use argument lists, not shell interpolation.
