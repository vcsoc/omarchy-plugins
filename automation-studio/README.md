# Automation Studio

Explicitly armed, allowlisted desktop automations.

Independent Omarchy plugin, initial release **0.1.0**. Uses a standalone GTK4 application launched from an Omarchy bar widget; it does not depend on other plugins in this repository.

## Install

```bash
cd automation-studio
./install.sh
```

Requires Omarchy with third-party plugins, Python 3.11+, `python-gobject` and `gtk4`.
Additional requirements: Hyprland; hyprsunset for nightlight actions; /sys/class/power_supply for power triggers.
The installer checks GTK and validates the manifest. It does not install system packages or alter Hyprland bindings. The tools required by individual actions must already be installed; missing tools are reported in the UI.

## Use

Click **Automation Studio** in the bar, or run:

```bash
omarchy-shell shell toggle automation-studio '{}'
# Also usable without installing the shell integration:
python3 app.py
```

Create a rule for an external-display or AC-power transition. Actions: notification, warm nightlight (4500 K), or disable nightlight. Click Arm rules. Monitoring runs every five seconds until Disarm or window close. Rules begin disarmed on every launch.

## Storage and privacy

Storage: rules.json.
Persistent plugin data, when used, lives under `$XDG_DATA_HOME/automation-studio/` (default `~/.local/share/automation-studio/`). These plugins do not upload user data. Screenshots, clipboard text, and session names may contain private information.
GTK application IDs prevent duplicate windows. Close the application to stop timers/monitoring; disabling the bar plugin does not close an already-running application.

## Limitations

Rules react to state transitions, not existing conditions on startup. No arbitrary shell execution, autostart, scheduling, or Bluetooth triggers. External displays mean connectors other than eDP/LVDS. Nightlight changes remain after disarming; use Disable nightlight to revert.

## Remove

Close the application, then run `./uninstall.sh`. Data is retained. Remove the plugin's data directory separately if desired.

## Development

```bash
python3 -m unittest discover -s tests -v
omarchy plugin validate .
```

`ui.py` is an independently vendored GTK helper; no sibling plugin imports are required. Commands use argument lists, not shell interpolation.
