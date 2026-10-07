#!/usr/bin/env bash
set -euo pipefail

plugin_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
python3 "$plugin_dir/global_radio.py" control stop >/dev/null 2>&1 || true
omarchy plugin disable global-radio 2>/dev/null || true
omarchy plugin remove global-radio --yes 2>/dev/null || true

echo "Global Radio was removed. Favorites and history were retained."
