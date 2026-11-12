#!/usr/bin/env bash
set -euo pipefail
src=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
python3 -c 'import gi; gi.require_version("Gtk", "4.0"); from gi.repository import Gtk'
command -v openssl >/dev/null
python3 - "$src" <<'PY'
import json, os, shlex, shutil, sys
from pathlib import Path
source=Path(sys.argv[1])
data=Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local/share'))
target=data/'installr/application'; target.mkdir(parents=True,exist_ok=True)
for name in ('app.py','core.py','ui.py','vcsoc-public.pem','README.md','LICENSE'):
    if source.resolve()!=target.resolve(): shutil.copy2(source/name,target/name)
launcher=Path.home()/'.local/bin/installr'; launcher.parent.mkdir(parents=True,exist_ok=True)
launcher.write_text('#!/bin/sh\nexec python3 '+shlex.quote(str(target/'app.py'))+' "$@"\n'); launcher.chmod(0o755)
apps=data/'applications'; apps.mkdir(parents=True,exist_ok=True)
# Desktop entry quoting differs from shell quoting.
program=str(target/'app.py').replace('\\','\\\\').replace('"','\\"').replace('`','\\`').replace('$','\\$')
(apps/'vcsoc-installr.desktop').write_text('[Desktop Entry]\nType=Application\nName=Installr\nComment=Manage signed VCSoc Omarchy plugins\nExec=python3 "'+program+'"\nIcon=system-software-install\nTerminal=false\nCategories=System;Settings;\n')
prefs=data/'installr/preferences.json'
if not prefs.exists():
    prefs.write_text(json.dumps({'library':str(source.parent)})); prefs.chmod(0o600)
print('Installr installed. Open Installr from the application launcher, or run ~/.local/bin/installr.')
PY
