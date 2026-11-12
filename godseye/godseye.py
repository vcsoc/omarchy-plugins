#!/usr/bin/env python3
"""Manage the local Godseye Vite server used by the Omarchy plugin."""

from __future__ import annotations

import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import urllib.request

PLUGIN_DIR = Path(__file__).resolve().parent
APP_DIR = PLUGIN_DIR / "app"
RUNTIME_DIR = Path(os.environ.get("XDG_RUNTIME_DIR", f"/tmp/godseye-{os.getuid()}")) / "godseye"
PID_FILE = RUNTIME_DIR / "server.pid"
LOG_FILE = RUNTIME_DIR / "server.log"
HOST = "127.0.0.1"
PORT = 4173
URL = f"http://{HOST}:{PORT}/"


def read_pid() -> int | None:
    try:
        return int(PID_FILE.read_text().strip())
    except (OSError, ValueError):
        return None


def owns_process(pid: int) -> bool:
    try:
        return Path(f"/proc/{pid}/cwd").resolve() == APP_DIR.resolve()
    except OSError:
        return False


def running_pid() -> int | None:
    pid = read_pid()
    if pid and owns_process(pid):
        return pid
    try:
        PID_FILE.unlink()
    except FileNotFoundError:
        pass
    return None


def healthy(timeout: float = 0.7) -> bool:
    try:
        with urllib.request.urlopen(URL, timeout=timeout) as response:
            return 200 <= response.status < 500
    except Exception:
        return False


def status() -> dict:
    pid = running_pid()
    return {
        "running": bool(pid and healthy()),
        "starting": bool(pid and not healthy()),
        "pid": pid,
        "url": URL,
        "log": str(LOG_FILE),
    }


def start() -> dict:
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    pid = running_pid()
    if not pid:
        vite = APP_DIR / "node_modules" / ".bin" / "vite"
        if not vite.exists():
            raise RuntimeError("Dependencies are missing. Run the plugin's install.sh first.")
        log = LOG_FILE.open("ab", buffering=0)
        env = os.environ.copy()
        env.update({"HOST": HOST, "PORT": str(PORT), "GEV_LAUNCHER": "omarchy"})
        process = subprocess.Popen(
            [str(vite), "--host", HOST, "--port", str(PORT), "--strictPort"],
            cwd=APP_DIR,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        PID_FILE.write_text(f"{process.pid}\n")
        pid = process.pid

    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if healthy():
            return status()
        if not owns_process(pid):
            break
        time.sleep(0.2)
    raise RuntimeError(f"Godseye did not start. See {LOG_FILE}")


def launch() -> dict:
    result = start()
    launcher = "omarchy-launch-or-focus-webapp"
    subprocess.Popen(
        [launcher, "Eye View", URL],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    result["launched"] = True
    return result


def stop() -> dict:
    pid = running_pid()
    if pid:
        try:
            os.killpg(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        deadline = time.monotonic() + 4
        while owns_process(pid) and time.monotonic() < deadline:
            time.sleep(0.1)
        if owns_process(pid):
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    try:
        PID_FILE.unlink()
    except FileNotFoundError:
        pass
    return status()


def main() -> int:
    command = sys.argv[1] if len(sys.argv) > 1 else "status"
    try:
        if command == "start":
            result = start()
        elif command == "launch":
            result = launch()
        elif command == "stop":
            result = stop()
        elif command == "status":
            result = status()
        elif command == "url":
            print(URL)
            return 0
        else:
            raise ValueError(f"unknown command: {command}")
        print(json.dumps(result))
        return 0
    except Exception as error:
        print(json.dumps({"running": False, "error": str(error), "url": URL, "log": str(LOG_FILE)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
