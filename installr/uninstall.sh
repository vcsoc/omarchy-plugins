#!/usr/bin/env bash
set -euo pipefail
rm -f "$HOME/.local/bin/installr" "${XDG_DATA_HOME:-$HOME/.local/share}/applications/vcsoc-installr.desktop"
rm -rf "${XDG_DATA_HOME:-$HOME/.local/share}/installr/application"
echo 'Installr removed. Plugin installations, backups, preferences, and signing keys were retained.'
