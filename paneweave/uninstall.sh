#!/usr/bin/env bash
set -euo pipefail

plugin_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
python3 "$plugin_dir/configure.py" remove
hyprctl reload >/dev/null 2>&1 || true
omarchy plugin disable paneweave 2>/dev/null || true
omarchy plugin remove paneweave --yes 2>/dev/null || true

echo "Paneweave was removed. Saved placements remain in ~/.local/state/paneweave/."
