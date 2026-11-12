#!/usr/bin/env python3
"""Read-only compatibility check. Does not load QML, lock, install or authenticate."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check():
    record = json.loads((HERE / 'provenance.json').read_text())
    expected = record['nativeServiceSha256']
    if digest(HERE / 'Service.qml') != expected:
        raise ValueError('Bundled security service differs from the reviewed native snapshot')
    native = Path(record['nativeService'])
    if not native.is_file() or digest(native) != expected:
        raise ValueError('Host Omarchy service changed or is absent; review compatibility before enabling')
    if not Path('/etc/pam.d/omarchy-lock-password').is_file():
        raise ValueError('Native password PAM configuration is missing')
    return 'PASS: native service matches; PAM configuration exists. Authentication is NOT tested.'


if __name__ == '__main__':
    try:
        print(check())
    except (ValueError, OSError, KeyError) as error:
        raise SystemExit(str(error))
