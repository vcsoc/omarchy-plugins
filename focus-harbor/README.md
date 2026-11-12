# Focus Harbor

A local focus timer and session history.

Independent Omarchy plugin, initial release **0.1.0**. Uses a standalone GTK4 application launched from an Omarchy bar widget; it does not depend on other plugins in this repository.

## Install

```bash
cd focus-harbor
./install.sh
```

Requires Omarchy with third-party plugins, Python 3.11+, `python-gobject` and `gtk4`.
Additional requirements: No additional commands.
The installer checks GTK and validates the manifest. It does not install system packages or alter Hyprland bindings. The tools required by individual actions must already be installed; missing tools are reported in the UI.

## Use

Click **Focus Harbor** in the bar, or run:

```bash
omarchy-shell shell toggle focus-harbor '{}'
# Also usable without installing the shell integration:
python3 app.py
```

Choose a task and 1–240 minutes, then Start. Finish or Cancel records the session. A desktop notification is sent when the timer completes. Closing the window records an interrupted session.

## Storage and privacy

Storage: history.json.
Persistent plugin data, when used, lives under `$XDG_DATA_HOME/focus-harbor/` (default `~/.local/share/focus-harbor/`). These plugins do not upload user data. Screenshots, clipboard text, and session names may contain private information.
GTK application IDs prevent duplicate windows. Close the application to stop timers/monitoring; disabling the bar plugin does not close an already-running application.

## Limitations

The application must remain running; it is not a persistent background service. No automatic workspace changes, website blocking, or notification suppression.

## Remove

Close the application, then run `./uninstall.sh`. Data is retained. Remove the plugin's data directory separately if desired.

## Development

```bash
python3 -m unittest discover -s tests -v
omarchy plugin validate .
```

`ui.py` is an independently vendored GTK helper; no sibling plugin imports are required. Commands use argument lists, not shell interpolation.
