# Sound Routes

Per-application playback volume and output routing.

Independent Omarchy plugin, initial release **0.1.0**. Uses a standalone GTK4 application launched from an Omarchy bar widget; it does not depend on other plugins in this repository.

## Install

```bash
cd sound-routes
./install.sh
```

Requires Omarchy with third-party plugins, Python 3.11+, `python-gobject` and `gtk4`.
Additional requirements: pactl (libpulse), PipeWire PulseAudio compatibility service.
The installer checks GTK and validates the manifest. It does not install system packages or alter Hyprland bindings. The tools required by individual actions must already be installed; missing tools are reported in the UI.

## Use

Click **Sound Routes** in the bar, or run:

```bash
omarchy-shell shell toggle sound-routes '{}'
# Also usable without installing the shell integration:
python3 app.py
```

Refresh to list playback streams and outputs. Choose an output per application, mute/unmute, or adjust the slider and click Set volume. Make default changes the default output for new streams.

## Storage and privacy

Storage: No plugin data; changes affect the running audio server..
Persistent plugin data, when used, lives under `$XDG_DATA_HOME/sound-routes/` (default `~/.local/share/sound-routes/`). These plugins do not upload user data. Screenshots, clipboard text, and session names may contain private information.
GTK application IDs prevent duplicate windows. Close the application to stop timers/monitoring; disabling the bar plugin does not close an already-running application.

## Limitations

Playback streams only, not microphones. Streams must be active to appear. Device reconnect behavior is controlled by PipeWire, not this plugin. No permanent routing rules are installed.

## Remove

Close the application, then run `./uninstall.sh`. Data is retained. Remove the plugin's data directory separately if desired.

## Development

```bash
python3 -m unittest discover -s tests -v
omarchy plugin validate .
```

`ui.py` is an independently vendored GTK helper; no sibling plugin imports are required. Commands use argument lists, not shell interpolation.
