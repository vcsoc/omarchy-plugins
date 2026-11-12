#!/usr/bin/env bash
set -euo pipefail
omarchy plugin disable automation-studio
omarchy plugin remove automation-studio --yes
echo 'Close any open Automation Studio window. Saved data is retained.'
