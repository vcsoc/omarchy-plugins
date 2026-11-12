#!/usr/bin/env bash
set -euo pipefail
omarchy plugin disable theme-workshop
omarchy plugin remove theme-workshop --yes
echo 'Close any open Theme Workshop window. Saved data is retained.'
