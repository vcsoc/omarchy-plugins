#!/usr/bin/env bash
set -euo pipefail

plugin_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
python3 "$plugin_dir/godseye.py" stop >/dev/null 2>&1 || true
omarchy plugin disable godseye 2>/dev/null || true
omarchy plugin remove godseye --yes 2>/dev/null || true

echo "Godseye was removed. Runtime logs were retained under \${XDG_RUNTIME_DIR:-/tmp}/godseye."
