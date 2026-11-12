#!/usr/bin/env bash
set -euo pipefail
src=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
target="${XDG_CONFIG_HOME:-$HOME/.config}/omarchy/plugins/theme-workshop"
python3 -c 'import gi; gi.require_version("Gtk", "4.0"); from gi.repository import Gtk' || { echo 'Install python-gobject and gtk4 first.' >&2; exit 1; }
omarchy plugin validate "$src"
if [[ "$src" != "$target" ]]; then
  mkdir -p "$target"
  cp "$src"/*.py "$src"/*.qml "$src"/*.json "$src"/*.sh "$src"/README.md "$src"/LICENSE "$target/"
fi
if [[ -f "$src/installr.json.sig" && "$src" != "$target" ]]; then cp "$src/installr.json.sig" "$target/"; fi
omarchy-shell shell rescanPlugins
omarchy plugin enable theme-workshop
echo 'Theme Workshop installed. Click its bar widget to open.'
