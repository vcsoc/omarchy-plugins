# Logitech Easy-Switch for Omarchy

An Omarchy shell plugin that keeps a compatible Logitech mouse on the same computer as its Easy-Switch keyboard.

It uses [Solaar](https://github.com/pwr-Solaar/Solaar) and Logitech HID++ `CHANGE HOST` notifications. When an Easy-Switch key is pressed, the keyboard switches normally and a generated Solaar rule moves the mouse to the channel paired with the same host name. Keyboard and mouse channel numbers do not need to match.

## Supported setup

- Omarchy with third-party shell plugin support
- Solaar 1.1.20 or newer
- A Logitech keyboard that reports Easy-Switch analytics notifications and supports `CHANGE HOST`
- A Logitech mouse that supports `CHANGE HOST`
- Both devices paired to the same computers

The MX Keys Mini and Lift Vertical Mouse are tested. Device support is detected from `solaar show`, rather than from a hard-coded model list.

## Install

Clone or copy this folder, then run:

```bash
./install.sh
```

The installer:

1. Installs the official Arch `solaar` package through `omarchy pkg add` when needed.
2. Discovers compatible connected devices.
3. Matches keyboard channels to mouse channels by Logitech host name.
4. Adds a marked, replaceable block to `~/.config/solaar/rules.yaml` without replacing unrelated rules.
5. Installs, validates, and enables the Omarchy plugin.

Wake both devices before installation. If more than one compatible keyboard or mouse is connected, select them explicitly:

```bash
./install.sh --keyboard "MX Keys Mini" --mouse "LIFT"
```

## Use

- Press Easy-Switch 1, 2, or 3 on the keyboard. The mouse follows to the host paired under the same name.
- Click the bar widget to see Solaar status and host mappings.
- Click a host in the popup to switch both devices from the current computer.
- Middle-click the widget to refresh status.
- **Open Solaar** opens the full Solaar interface.
- **Reconfigure** rediscovers devices and regenerates only this plugin's marked rules.

CLI examples:

```bash
python3 easy_switch.py status
python3 easy_switch.py configure
python3 easy_switch.py switch 2
```

## Multi-computer limitation

The computer currently connected to the keyboard must be running software that reacts to the outgoing switch notification. A computer cannot hear keyboard events after the keyboard has switched away from it.

For keyboard-controlled switching in every direction, install this plugin or equivalent Solaar rules on each Linux/Omarchy computer. Windows and macOS computers can instead use Logi Options+ Enhanced Easy-Switch. Without software on the other computer, switch the keyboard back normally and use the mouse's underside channel button once.

This is the same architectural limitation documented by Logitech: Enhanced Easy-Switch software must run on every participating computer.

## Safety and configuration ownership

Generated rules are enclosed by:

```text
# BEGIN omarchy-logitech-easy-switch
# END omarchy-logitech-easy-switch
```

Reconfiguration replaces only that block. Uninstallation removes only that block and `~/.config/solaar/easy-switch.json`; Solaar and unrelated rules remain untouched.

To uninstall:

```bash
./uninstall.sh
```

## Upstream status

Solaar 1.1.20 can process raw `CHANGE HOST` notifications using `Feature` and `TestBytes` rule conditions. The plugin uses that released functionality. Solaar PR [#3259](https://github.com/pwr-Solaar/Solaar/pull/3259) proposes friendlier synthetic host-switch key events but is not required here.
