#!/usr/bin/env bash
set -euo pipefail
omarchy plugin disable deskdrop
omarchy plugin remove deskdrop --yes
echo 'Close any open DeskDrop window. Saved data is retained.'
