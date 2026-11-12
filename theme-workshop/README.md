# Theme Workshop

A searchable visual theme gallery with full-size previews, palette/wallpaper mock-ups, explicit apply and rollback.

Independent Omarchy plugin, release **0.2.0**. Uses a standalone GTK4 application launched from an Omarchy bar widget; it does not depend on other plugins in this repository.

## Install

```bash
cd theme-workshop
./install.sh
```

Requires Omarchy with third-party plugins, Python 3.11+, `python-gobject` and `gtk4`.
Additional requirements: Omarchy theme CLI; Python 3.11+ for tomllib.
The installer checks GTK and validates the manifest. It does not install system packages or alter Hyprland bindings. The tools required by individual actions must already be installed; missing tools are reported in the UI.

## Use

Click **Theme Workshop** in the bar, or run:

```bash
omarchy-shell shell toggle theme-workshop '{}'
# Also usable without installing the shell integration:
python3 app.py
```

1. Browse screenshot cards or search by name. The active theme has a **CURRENT** badge.
2. Click a card for its large, theme-provided screenshot and color swatches.
3. Toggle **Show palette & wallpaper mock-up** to see a terminal, file window and bar styled from the actual colors.toml. **Next wallpaper** previews backgrounds without changing your desktop.
4. Click **Apply <theme>…** near the preview heading and confirm. The current theme is saved first.
5. **Restore previous theme…** asks for confirmation before reapplying that saved theme.

Images decode off the UI thread. User palettes overlay stock colors; user preview images and extra backgrounds are discovered alongside stock assets. Missing screenshots fall back to illustrative palette mock-ups.

## Storage and privacy

Storage: previous.json.
Persistent plugin data, when used, lives under `$XDG_DATA_HOME/theme-workshop/` (default `~/.local/share/theme-workshop/`). These plugins do not upload user data. Screenshots, clipboard text, and session names may contain private information.
GTK application IDs prevent duplicate windows. Close the application to stop timers/monitoring; disabling the bar plugin does not close an already-running application.

## Limitations

Theme screenshots are provided by installed themes; they may differ from your applications or custom overrides. Mock-ups use real palette colors and wallpapers but simulate layout, fonts and application contents. This is not a live compositor preview. Cycling preview wallpapers does not apply or persist wallpaper selection. Palette/font editing is not included. Applying uses Omarchy’s supported theme commands; packaged source files are never edited. Rollback restores the theme name, not arbitrary manual customizations.

## Remove

Close the application, then run `./uninstall.sh`. Data is retained. Remove the plugin's data directory separately if desired.

## Development

```bash
python3 -m unittest discover -s tests -v
omarchy plugin validate .
```

`ui.py` is an independently vendored GTK helper; no sibling plugin imports are required. Commands use argument lists, not shell interpolation.
