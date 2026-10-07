#!/usr/bin/env bash
set -euo pipefail
omarchy plugin disable syobs
omarchy plugin remove syobs --yes
hypr_config="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/hyprland.lua"
if [[ -f "$hypr_config" ]] && grep -Fqx -- '-- syobs-window-rule begin' "$hypr_config"; then
  cp -a "$hypr_config" "$hypr_config.bak.syobs-uninstall.$(date +%Y%m%d%H%M%S)"
  python3 - "$hypr_config" <<'PY'
from pathlib import Path
import sys
path=Path(sys.argv[1]); text=path.read_text()
rule='''\n-- syobs-window-rule begin
-- Match the application window only, not GTK dialogs or other applications.
o.window({ class = "^org.omarchy.community.syobs$", initial_title = "^SyObs$" }, {
  float = true,
  size = { 1280, 880 },
  move = { "(monitor_w-1280)/2", "64" },
})
-- syobs-window-rule end
'''
if text.count(rule)==1: path.write_text(text.replace(rule,'',1))
else: print('SyObs window rule was edited; leaving it in place.',file=sys.stderr)
PY
  if command -v hyprctl >/dev/null 2>&1 && [[ -n ${HYPRLAND_INSTANCE_SIGNATURE:-} ]]; then
    hyprctl reload >/dev/null
    hyprctl configerrors
  fi
fi
echo 'Close any open SyObs window. Saved data is retained.'
