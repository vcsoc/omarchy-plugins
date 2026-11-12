#!/usr/bin/env bash
set -euo pipefail

source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
target_dir="${XDG_CONFIG_HOME:-$HOME/.config}/omarchy/plugins/godseye"

command -v omarchy >/dev/null 2>&1 || { echo "error: Omarchy is required" >&2; exit 1; }
command -v node >/dev/null 2>&1 || { echo "error: Node.js is required" >&2; exit 1; }
command -v npm >/dev/null 2>&1 || { echo "error: npm is required" >&2; exit 1; }
command -v python3 >/dev/null 2>&1 || { echo "error: Python 3 is required" >&2; exit 1; }

node_major=$(node -p 'Number(process.versions.node.split(".")[0])')
if (( node_major < 24 )); then
  echo "error: Godseye requires Node.js 24 or newer" >&2
  exit 1
fi

omarchy plugin validate "$source_dir"

# Stop the old server before replacing its working tree; Vite may otherwise
# recreate cache files while the installer is removing the directory.
if [[ -x "$target_dir/godseye.py" ]]; then
  python3 "$target_dir/godseye.py" stop >/dev/null 2>&1 || true
fi

if [[ "$source_dir" == "$target_dir" ]]; then
  (cd "$target_dir/app" && npm ci --ignore-scripts)
else
  temporary=$(mktemp -d -t godseye.XXXXXX)
  saved_env=$(mktemp -t godseye-env.XXXXXX)
  trap 'rm -rf "$temporary" "$saved_env"' EXIT
  chmod 600 "$saved_env"
  env_saved=false
  if [[ -f "$target_dir/app/.env" ]]; then
    cp "$target_dir/app/.env" "$saved_env"
    env_saved=true
  fi

  cp -a "$source_dir"/. "$temporary"/
  rm -rf "$temporary/app/node_modules"
  (cd "$temporary/app" && npm ci --ignore-scripts)
  if [[ "$env_saved" == true ]]; then
    cp "$saved_env" "$temporary/app/.env"
    chmod 600 "$temporary/app/.env"
  fi

  mkdir -p "$(dirname -- "$target_dir")"
  rm -rf "$target_dir"
  mv "$temporary" "$target_dir"
  trap - EXIT
  rm -f "$saved_env"
fi

omarchy-shell shell rescanPlugins >/dev/null
omarchy plugin enable godseye

echo "Godseye is installed and enabled. Add its widget from Omarchy Settings > Bar."
