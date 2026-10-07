#!/usr/bin/env bash
set -euo pipefail

source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
target_dir="${XDG_CONFIG_HOME:-$HOME/.config}/omarchy/plugins/global-radio"

command -v omarchy >/dev/null 2>&1 || { echo "error: Omarchy is required" >&2; exit 1; }
command -v python3 >/dev/null 2>&1 || { echo "error: Python 3 is required" >&2; exit 1; }
command -v mpv >/dev/null 2>&1 || { echo "error: mpv is required" >&2; exit 1; }

omarchy plugin validate "$source_dir"
temporary=$(mktemp -d -t global-radio.XXXXXX)
trap 'rm -rf "$temporary"' EXIT
cp -a "$source_dir"/. "$temporary"/
find "$temporary" -type d -name __pycache__ -prune -exec rm -rf {} +
mkdir -p "$(dirname -- "$target_dir")"
rm -rf "$target_dir"
mv "$temporary" "$target_dir"
trap - EXIT
omarchy-shell shell rescanPlugins >/dev/null
omarchy plugin enable global-radio

echo "Global Radio is installed and enabled."
