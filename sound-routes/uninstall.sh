#!/usr/bin/env bash
set -euo pipefail
omarchy plugin disable sound-routes
omarchy plugin remove sound-routes --yes
echo 'Close any open Sound Routes window. Saved data is retained.'
