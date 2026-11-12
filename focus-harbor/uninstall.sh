#!/usr/bin/env bash
set -euo pipefail
omarchy plugin disable focus-harbor
omarchy plugin remove focus-harbor --yes
echo 'Close any open Focus Harbor window. Saved data is retained.'
