# Omarchy community plugins

Each subfolder is an independent plugin. Validate or install only the plugins you want; there is no bulk installer and no shared runtime dependency between these projects.

## Existing projects

| Folder | Purpose |
|---|---|
| `timez/` | World clocks and meeting time planning |
| `global-radio/` | Worldwide internet radio and globe browser |
| `godseye/` | Planetary intelligence console |
| `logitech-easy-switch/` | Logitech keyboard/mouse switching synchronization |
| `paneweave/` | Window layouts, floating placement, and zone editing |

## Independent GTK plugins

| Folder | Implemented features |
|---|---|
| `deskdrop/` | Persistent shelf, file/text drops, clipboard paste/copy, outbound drag |
| `focus-harbor/` | Focus timer, task labels, completion notifications, local history |
| `sound-routes/` | Per-playback-stream output selection, volume, mute, default output |
| `screen-atlas/` | Monitor/workspace lists, app focus, workspace transfers |
| `syobs/` | Task-first console with historical graph contributor tooltips, independent GPU/VM polling, and confirmed stop controls (0.6.0) |
| `recall-lens/` | Manual screenshot capture, local OCR indexing/search, deletion |
| `automation-studio/` | Opt-in display/power transition rules and allowlisted actions |
| `theme-workshop/` | Searchable screenshot gallery, palette/wallpaper mock-ups, apply and rollback (0.2.0) |

The new plugins use Python 3.11+, GTK4, and PyGObject, with Omarchy QML launchers and bar widgets. Individual tools such as `pactl`, `grim`, and `tesseract` are documented in each plugin README. These are initial implementations, not complete versions of all proposed concepts: for example Screen Atlas has no live thumbnails, and Theme Workshop has no custom palette editor yet.

## Installr: signed plugin manager

`installr/` contains a GTK installer that recursively discovers `installr.json` markers, verifies VCSoc Ed25519 release signatures, installs/uninstalls selected plugins, and backs up declared configuration. All 13 plugin projects include signed release metadata. Existing installations without markers are shown as unsigned until reinstalled from a signed release.

```bash
python3 installr/app.py
# Optional application-launcher installation:
./installr/install.sh
```

See [Installr's README](installr/README.md) for trust, signing-key handling, backup privacy, and publishing updated releases. Changing a signed plugin file requires re-signing its release before Installr can execute it.

## Install one plugin

```bash
cd deskdrop
./install.sh
```

Or try its standalone application without installing the bar integration:

```bash
python3 deskdrop/app.py
```

No plugin is installed or enabled merely by being present in this repository.

## Test one plugin

```bash
python3 -m unittest discover -s deskdrop/tests -v
omarchy plugin validate ./deskdrop
```

Close a standalone application before uninstalling. Uninstallers preserve user data; refer to the corresponding README for data locations, privacy, and limitations.
