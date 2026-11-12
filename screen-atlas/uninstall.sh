#!/usr/bin/env bash
set -euo pipefail
omarchy plugin disable screen-atlas
omarchy plugin remove screen-atlas --yes
echo 'Close any open Screen Atlas window. Saved data is retained.'
