#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
qml=/usr/lib/qt6/bin/qml
[[ -x "$qml" ]] || { echo 'Qt 6 qml runner is required.' >&2; exit 1; }
# An ordinary window containing presentation only. No shell IPC or PAM.
exec "$qml" "$here/Preview.qml"
