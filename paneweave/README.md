# Paneweave

Paneweave is an independent window-layout plugin for Omarchy and Hyprland. It provides reusable zone arrangements, exact placement snapshots, adjustable inner and desktop-edge gaps, automatic tiling, free overlapping windows, edge/window snapping, and Hyprland tabbed groups. Its name, code, and interface are original and it is not affiliated with or endorsed by Microsoft.

## Install

From this folder:

```bash
./install.sh
```

The installer validates and enables the Omarchy bar plugin, adds one clearly marked block to `~/.config/hypr/bindings.lua`, enables Hyprland's built-in floating-window snapping, and reloads and validates Hyprland. It does not replace existing configuration.

Add **Paneweave** through **Omarchy Settings → Bar** if it is not placed automatically.

## Use

Open the bar panel and choose:

- The display selector lists every connected monitor and its active workspace. Choose a display to edit its mode and zones. In the default **This workspace only** scope, other workspaces and displays are not changed.
- Each monitor keeps its own free-form zone design; switching display tabs preserves in-progress drafts.
- The current-mode card identifies **Dwindle tiling**, **Scrolling tiling**, **Free workspace**, a zoned layout, or a mixed workspace for the selected display.
- Use the horizontal slider to choose 1–6 columns and the vertical slider to choose 1–6 rows. The canvas previews the resulting zones; select **Apply** to place the workspace windows.
- Adjust **Between windows** and **Desktop border** from 0–32 pixels. Both values are saved and reflected in the preview.
- If there are more apps than selected zones, additional apps share those zones as overlapping windows.
- **Main left** or **Main right** for a large primary pane and stacked secondary panes.
- **Dwindle tiling** explicitly selects Hyprland's Dwindle layout and tiles every window. Repeated clicks leave it tiled; it never toggles into floating mode.
- **Scrolling tiling** explicitly selects a horizontal strip of tiled columns. Off-screen columns are intentional in this mode; use **Previous app / Next app** to bring apps into view, or choose **Dwindle tiling** to fit tiles on-screen. Omarchy's **Super+L** also toggles Dwindle/Scrolling.
- Native layout choices are saved in `~/.local/state/omarchy/workspace-layouts/<id>.lua`, shared with Omarchy's layout toggle (respecting `XDG_STATE_HOME`). The mode indicator reads the compositor's actual layout, including changes made outside Paneweave.
- **Free workspace** to pull every app on the workspace into floating mode while keeping them independently movable. In this mode the canvas becomes a free-form zone editor: drag zones, resize them from the lower-right handle, add or remove zones, reset the design, and apply it to running apps.
- **Rotate places** to move each open app into the next app's current rectangle without changing the overall split.
- **Float active** to switch the focused app between tiling and free placement.
- **Stack active** to toggle a Hyprland tabbed window group. Omarchy's existing `SUPER+ALT+Arrow` shortcuts move adjacent windows into that group, `SUPER+ALT+TAB` switches tabs, and `SUPER+ALT+G` removes a window.
- **Save current** and **Restore saved** to preserve exact positions and sizes. Restore uses floating geometry so the placement remains exact; select **Automatic tiling** whenever you want dynamic splitting again.

### Free placement and docking

Hold **SHIFT** and left-drag any app. Paneweave pulls a tiled app into floating mode and hands the drag to Hyprland. Floating apps can overlap freely. While dragging, Hyprland snaps the window to monitor edges and next to other floating windows; continue moving past the snap point to overlap them.

The ordinary Omarchy **SUPER + left-drag** and **SUPER + right-drag** controls remain unchanged. Be aware that SHIFT + left-drag is captured globally while Paneweave is installed, rather than being delivered to the application under the pointer.

## Command line

```bash
~/.config/omarchy/plugins/paneweave/paneweave.py status
~/.config/omarchy/plugins/paneweave/paneweave.py layout grid
~/.config/omarchy/plugins/paneweave/paneweave.py layout main-left
~/.config/omarchy/plugins/paneweave/paneweave.py grid 2 3 8 8
~/.config/omarchy/plugins/paneweave/paneweave.py spacing 12 16
~/.config/omarchy/plugins/paneweave/paneweave.py custom '[{"x":0.05,"y":0.05,"w":0.6,"h":0.9},{"x":0.67,"y":0.05,"w":0.28,"h":0.9}]'
~/.config/omarchy/plugins/paneweave/paneweave.py tile
~/.config/omarchy/plugins/paneweave/paneweave.py float-all
~/.config/omarchy/plugins/paneweave/paneweave.py rotate
~/.config/omarchy/plugins/paneweave/paneweave.py toggle-float
~/.config/omarchy/plugins/paneweave/paneweave.py stack
~/.config/omarchy/plugins/paneweave/paneweave.py save work
~/.config/omarchy/plugins/paneweave/paneweave.py restore work
```

### Settings: workspace scope

Open **Settings** in the panel (or run `omarchy-shell paneweave settings`):

Version 1.1.1 gives the nested panel a content-versioned QML URL. This prevents the shell's shared component cache from continuing to display an older panel after the installed files change. A shell restart was used once to load the corrected wrapper; subsequent Panel.qml changes are detected by its content hash.

- **This workspace only** (default): independent spacing and custom-zone preferences for each workspace. Layout/mode commands affect the selected display's workspace. The editor also keeps separate in-session zone/grid drafts as you switch workspaces.
- **All workspaces**: layout, custom-grid/custom-zone, and Dwindle/Scrolling/Free commands affect every existing regular workspace on connected displays, including inactive workspaces. Geometry is calculated separately for each display; focus is not switched. Special/scratchpad workspaces are excluded. Spacing/custom-zone defaults are shared.

Switching scope only saves your preference—it does not rearrange anything or discard local profiles. Returning to local scope restores those editor preferences, not prior live window geometry. New workspaces inherit shared spacing/zone defaults; there is no background auto-arranger, so apply a layout when needed. Spacing sliders save values used on the next Apply, as before.

Scrolling navigation, rotate, snapshot save/restore, drag, float-active and stack actions remain local. The editor displays the active scope at all times. Commands pin the UI-selected workspace so switching focus while an action is queued does not redirect it elsewhere.

CLI: `paneweave.py scope workspace` or `paneweave.py scope all`.

Layout, mode and spacing commands accept an optional monitor name as their final positional argument; the UI supplies it automatically. In local scope, omitting it uses the focused display. `--workspace <id>` optionally pins the workspace. In all-workspaces scope, the monitor argument does not restrict the operation. Snapshots are stored in `~/.local/state/paneweave/snapshots.json` and match running apps by Hyprland stable ID, then title/class fallbacks.

## Requirements

- Omarchy with third-party bar-widget support
- Hyprland with Lua configuration (current Omarchy)
- Python 3.9+

Paneweave has no third-party Python dependencies and makes no network requests.

## Remove

```bash
~/.config/omarchy/plugins/paneweave/uninstall.sh
```

The marked Hyprland block is removed without touching other bindings. Saved placements are retained; remove `~/.local/state/paneweave/` separately to erase them.
