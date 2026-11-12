#!/usr/bin/env bash
set -euo pipefail

source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
target_dir="${XDG_CONFIG_HOME:-$HOME/.config}/omarchy/plugins/paneweave"

command -v omarchy >/dev/null 2>&1 || { echo "error: Omarchy is required" >&2; exit 1; }
command -v omarchy-shell >/dev/null 2>&1 || { echo "error: Omarchy shell is required" >&2; exit 1; }
command -v hyprctl >/dev/null 2>&1 || { echo "error: Hyprland is required" >&2; exit 1; }
command -v python3 >/dev/null 2>&1 || { echo "error: Python 3 is required" >&2; exit 1; }

omarchy plugin validate "$source_dir"
before_errors=$(hyprctl configerrors 2>/dev/null || true)

if [[ "$source_dir" != "$target_dir" ]]; then
  temporary=$(mktemp -d -t paneweave.XXXXXX)
  trap 'rm -rf "$temporary"' EXIT
  cp -a "$source_dir"/. "$temporary"/
  mkdir -p "$(dirname -- "$target_dir")"
  rm -rf "$target_dir"
  mv "$temporary" "$target_dir"
  trap - EXIT
fi

chmod +x "$target_dir/paneweave.py" "$target_dir/configure.py" "$target_dir/install.sh" "$target_dir/uninstall.sh"
python3 "$target_dir/configure.py" install
hyprctl reload >/dev/null
after_errors=$(hyprctl configerrors 2>/dev/null || true)
if [[ -n "$after_errors" && "$after_errors" != "$before_errors" ]]; then
  python3 "$target_dir/configure.py" remove
  hyprctl reload >/dev/null
  echo "error: Paneweave's Hyprland configuration was rejected:" >&2
  echo "$after_errors" >&2
  exit 1
fi

omarchy-shell shell rescanPlugins >/dev/null
omarchy plugin enable paneweave

echo "Paneweave is installed and enabled. Add it through Omarchy Settings > Bar."
