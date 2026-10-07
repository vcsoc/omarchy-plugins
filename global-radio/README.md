# Global Radio

A worldwide internet-radio plugin for the Omarchy shell.

Global Radio provides a draggable, deeply zoomable globe with country boundaries and around a thousand station signals; animated continent shortcuts; directory search; popular stations; random tuning; favorites; listening history; and an independent `mpv` player with previous, pause, next, stop, and volume controls. Its floating window is non-modal, so applications and the desktop remain interactive around it.

## Install

From this folder:

```bash
./install.sh
```

Or manually:

```bash
omarchy plugin validate ./global-radio
cp -r ./global-radio ~/.config/omarchy/plugins/global-radio
omarchy-shell shell rescanPlugins
omarchy plugin enable global-radio
```

## Controls

- **Left-click bar icon:** open or close Global Radio
- **Middle-click bar icon:** play a random station
- **Right-click bar icon:** stop playback
- **Wheel over bar icon:** adjust radio volume
- **Drag the GLOBAL RADIO title:** move the floating window; its monitor and position are remembered
- **SUPER + right-drag:** resize freely; the globe grows in both dimensions while the right-aligned station list keeps a fixed width and only changes height
- **Drag globe:** rotate
- **Wheel over globe:** zoom up to 6×; deep zoom reveals non-overlapping station labels
- **Hover a station signal:** show station details after a short delay
- **Click station signal or list row:** play station
- **Click a station-row star:** favorite or unfavorite without starting playback
- **Click continent name above the station list:** rotate and frame that region
- **Bottom controls:** favorite, previous station, pause/play, next station, stop, mute/unmute, and volume; hover any control for a description
- **Space:** pause or resume
- **R:** random station
- **F:** favorite selected station
- **Escape:** clear non-empty search text first; otherwise close
- **SUPER + SHIFT + R:** show or hide Global Radio (configured in `~/.config/hypr/bindings.lua`)

The popup supports station-name search, popular stations, evenly spaced continent navigation, favorites, and listening history. Selecting another station always starts/resumes playback. If its saved monitor is disconnected, the window returns centered on the primary display. On first launch after a shell restart, the window remains transparent until its saved geometry is applied, avoiding a visible center-to-saved-position jump.

## Data and storage

Station data comes from the community-maintained [Radio Browser](https://www.radio-browser.info/) directory. Country boundaries use public-domain Natural Earth data; details are in `assets/NOTICE.md`. Search and directory responses are cached under:

```text
~/.cache/global-radio/
```

Favorites, history, volume, and the last station are stored under:

```text
~/.local/share/global-radio/state.json
```

Player state and logs are stored in `$XDG_RUNTIME_DIR/global-radio/`.

Station names, locations, metadata, and stream URLs are community supplied. Global Radio accepts only HTTP and HTTPS streams and rejects hosts that initially resolve to local or private addresses. Streams still connect directly to third-party servers and may be unencrypted.

## Requirements

- Omarchy shell with third-party overlay and bar-widget support
- Python 3.9+
- `mpv`
- Network access to the Radio Browser directory and selected stations

These are present in a standard Omarchy installation.

## Remove

```bash
./uninstall.sh
```

Uninstallation stops the player and removes the plugin. Saved favorites and history are retained. Delete `~/.local/share/global-radio/` separately if you also want to remove user data.
