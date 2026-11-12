# Recall Lens

A manual screenshot library with local OCR search.

Independent Omarchy plugin, initial release **0.1.0**. Uses a standalone GTK4 application launched from an Omarchy bar widget; it does not depend on other plugins in this repository.

## Install

```bash
cd recall-lens
./install.sh
```

Requires Omarchy with third-party plugins, Python 3.11+, `python-gobject` and `gtk4`.
Additional requirements: grim, tesseract, and a language pack (e.g. tesseract-data-eng).
The installer checks GTK and validates the manifest. It does not install system packages or alter Hyprland bindings. The tools required by individual actions must already be installed; missing tools are reported in the UI.

## Use

Click **Recall Lens** in the bar, or run:

```bash
omarchy-shell shell toggle recall-lens '{}'
# Also usable without installing the shell integration:
python3 app.py
```

Click Capture + OCR. The window hides briefly, grim captures the desktop, and tesseract indexes the text. Type to search, open an image, or Delete to remove it and its index entry.

## Storage and privacy

Storage: index.json and captured PNG files.
Persistent plugin data, when used, lives under `$XDG_DATA_HOME/recall-lens/` (default `~/.local/share/recall-lens/`). These plugins do not upload user data. Screenshots, clipboard text, and session names may contain private information.
GTK application IDs prevent duplicate windows. Close the application to stop timers/monitoring; disabling the bar plugin does not close an already-running application.

## Limitations

Captures the entire desktop, not a selected region. OCR is local and language accuracy depends on installed data. No automatic captures, cloud upload, annotations, or application links. Keep sensitive information off screen before capture. Failed OCR removes its new image.

## Remove

Close the application, then run `./uninstall.sh`. Data is retained. Remove the plugin's data directory separately if desired.

## Development

```bash
python3 -m unittest discover -s tests -v
omarchy plugin validate .
```

`ui.py` is an independently vendored GTK helper; no sibling plugin imports are required. Commands use argument lists, not shell interpolation.
