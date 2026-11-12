#!/usr/bin/env bash
set -euo pipefail

plugin_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
target_dir="${XDG_CONFIG_HOME:-$HOME/.config}/omarchy/plugins/logitech-easy-switch"

if ! command -v omarchy >/dev/null 2>&1; then
  echo "error: Omarchy is required" >&2
  exit 1
fi

if ! command -v solaar >/dev/null 2>&1; then
  echo "Installing Solaar from the Arch repository…"
  omarchy pkg add solaar
fi

echo "Discovering compatible Logitech devices and matching their host names…"
python3 "$plugin_dir/easy_switch.py" configure "$@"

echo "Installing the Omarchy plugin…"
mkdir -p "$(dirname -- "$target_dir")"
tmp_dir=$(mktemp -d -t logitech-easy-switch.XXXXXX)
trap 'rm -rf "$tmp_dir"' EXIT
cp -a "$plugin_dir"/. "$tmp_dir"/
find "$tmp_dir" -type d -name __pycache__ -prune -exec rm -rf {} +
rm -rf "$target_dir"
mv "$tmp_dir" "$target_dir"
trap - EXIT

omarchy plugin validate "$target_dir"
omarchy-shell shell rescanPlugins >/dev/null
omarchy plugin enable logitech-easy-switch

echo
echo "Logitech Easy-Switch is installed."
echo "Its Solaar rules are in ${XDG_CONFIG_HOME:-$HOME/.config}/solaar/rules.yaml."
echo "Press a keyboard Easy-Switch key to move the linked mouse to the matching host."
