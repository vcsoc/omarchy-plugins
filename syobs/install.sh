#!/usr/bin/env bash
set -euo pipefail
src=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
target="${XDG_CONFIG_HOME:-$HOME/.config}/omarchy/plugins/syobs"
python3 -c 'import gi; gi.require_version("Gtk", "4.0"); gi.require_foreign("cairo"); from gi.repository import Gtk' || { echo 'Install python-gobject, python-cairo and gtk4 first.' >&2; exit 1; }
omarchy plugin validate "$src"
if [[ "$src" != "$target" ]]; then
  mkdir -p "$target"
  cp "$src"/*.py "$src"/*.qml "$src"/*.json "$src"/*.sh "$src"/*.md "$src"/LICENSE "$target/"
fi
if [[ -f "$src/installr.json.sig" && "$src" != "$target" ]]; then cp "$src/installr.json.sig" "$target/"; fi
omarchy-shell shell rescanPlugins
omarchy plugin enable syobs
# Keep SyObs near the bar without affecting any other app. A named block makes
# reinstall idempotent and allows uninstall to remove only this exact rule.
hypr_config="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/hyprland.lua"
if [[ -f "$hypr_config" ]] && ! grep -Fqx -- '-- syobs-window-rule begin' "$hypr_config"; then
  backup="$hypr_config.bak.syobs.$(date +%Y%m%d%H%M%S)"
  cp -a "$hypr_config" "$backup"
  cat >> "$hypr_config" <<'RULE'

-- syobs-window-rule begin
-- Match the application window only, not GTK dialogs or other applications.
o.window({ class = "^org.omarchy.community.syobs$", initial_title = "^SyObs$" }, {
  float = true,
  size = { 1280, 880 },
  move = { "(monitor_w-1280)/2", "64" },
})
-- syobs-window-rule end
RULE
  if command -v hyprctl >/dev/null 2>&1 && [[ -n ${HYPRLAND_INSTANCE_SIGNATURE:-} ]]; then
    if ! hyprctl reload >/dev/null || ! errors=$(hyprctl configerrors) || [[ -n "$errors" && "$errors" != "ok" ]]; then
      cp -a "$backup" "$hypr_config"
      hyprctl reload >/dev/null || true
      echo "SyObs window rule failed validation; original Hyprland config restored: ${errors:-reload failed}" >&2
      exit 1
    fi
  fi
fi
echo 'SyObs installed. Click its bar widget to open.'
