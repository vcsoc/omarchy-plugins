#!/usr/bin/env bash
set -euo pipefail

plugin_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
python3 "$plugin_dir/easy_switch.py" remove
omarchy plugin disable logitech-easy-switch 2>/dev/null || true
omarchy plugin remove logitech-easy-switch --yes 2>/dev/null || true

echo "Removed Logitech Easy-Switch plugin and its managed Solaar rules."
echo "Solaar itself and any unrelated Solaar configuration were left installed."
