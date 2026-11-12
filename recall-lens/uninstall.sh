#!/usr/bin/env bash
set -euo pipefail
omarchy plugin disable recall-lens
omarchy plugin remove recall-lens --yes
echo 'Close any open Recall Lens window. Saved data is retained.'
