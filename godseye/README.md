# Godseye for Omarchy

Godseye integrates the [God's Eye View](https://github.com/bilawalsidhu/gods-eye-view) live planetary intelligence console directly into Omarchy. It provides a shell overlay entry point, an optional bar widget, and a focused Omarchy web-app window containing the complete console.

The globe starts keyless with imagery, terrain, aircraft, satellites, earthquakes, public cameras, radio, and launch data. Optional provider keys can be entered from the app's **POWER UP** panel and are saved locally in `app/.env`.

## Install

From this folder:

```bash
./install.sh
```

The installer validates the plugin, installs locked Node dependencies, copies it to `~/.config/omarchy/plugins/godseye`, rescans the shell, and enables it. Add **Godseye** to the bar through **Omarchy Settings → Bar**.

## Controls

- **Left-click bar icon:** launch or focus the Godseye web-app window
- **Right-click bar icon:** stop the local Godseye server
- **Use normal Omarchy window controls:** move, resize, fullscreen, or close the web app
- Closing the window leaves the local server warm for fast reopening

The server listens only on `127.0.0.1:4173` and is started on demand. Runtime PID and logs live under `$XDG_RUNTIME_DIR/godseye/`.

You can also launch or focus it directly:

```bash
omarchy-shell shell toggle godseye '{}'
```

## Requirements

- Omarchy 4 with third-party overlay and bar-widget support
- An Omarchy-supported Chromium browser
- Node.js 24 or newer and npm
- Python 3
- Network access for live public data sources

## Development

The packaged web application is under `app/`. After changing its dependencies, regenerate its lock file. Shell plugin files hot-reload from the installed plugin directory; use this after changing the source copy:

```bash
./install.sh
```

## Remove

```bash
~/.config/omarchy/plugins/godseye/uninstall.sh
```

Provider keys in the installed `app/.env` are removed with the plugin. Back that file up first if you want to retain them.

## License and attribution

The embedded application is derived from Bilawal Sidhu's **God's Eye View** project and remains under its included license (`app/LICENSE`). The Omarchy integration files are provided under the same MIT license. Data-provider attribution remains available within the application.
