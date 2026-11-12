#!/usr/bin/env python3
"""Discover Logitech Easy-Switch devices and maintain Solaar synchronization rules."""

from __future__ import annotations

import argparse
import glob
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time
from typing import Any

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "solaar"
STATE_FILE = CONFIG_DIR / "easy-switch.json"
RULES_FILE = CONFIG_DIR / "rules.yaml"
BEGIN_MARKER = "# BEGIN omarchy-logitech-easy-switch"
END_MARKER = "# END omarchy-logitech-easy-switch"


class EasySwitchError(RuntimeError):
    pass


def run(*args: str, check: bool = True, timeout: int = 20) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(args, text=True, capture_output=True, check=check, timeout=timeout)
    except FileNotFoundError as error:
        raise EasySwitchError(f"Required command not found: {args[0]}") from error
    except subprocess.CalledProcessError as error:
        detail = (error.stderr or error.stdout or str(error)).strip()
        raise EasySwitchError(detail) from error
    except subprocess.TimeoutExpired as error:
        raise EasySwitchError(f"Command timed out: {' '.join(args)}") from error


def solaar_show() -> str:
    if not shutil.which("solaar"):
        raise EasySwitchError("Solaar is not installed")
    outputs: list[str] = []
    for path in sorted(glob.glob("/dev/hidraw*")):
        hidraw = Path(path).name
        uevent = Path("/sys/class/hidraw") / hidraw / "device/uevent"
        try:
            if "0000046D" not in uevent.read_text().upper():
                continue
        except OSError:
            continue
        try:
            result = run("solaar", "-D", path, "show", check=False, timeout=12)
        except EasySwitchError:
            continue
        if "Device path" in result.stdout:
            outputs.append(result.stdout)
    if not outputs:
        raise EasySwitchError("No responsive Logitech HID++ devices found; wake both devices and try again")
    return "\n".join(outputs)


def parse_devices(output: str) -> list[dict[str, Any]]:
    starts = list(re.finditer(r"(?m)^([^\s].*)\n     Device path\s+:", output))
    devices: list[dict[str, Any]] = []
    for index, match in enumerate(starts):
        block = output[match.start() : starts[index + 1].start() if index + 1 < len(starts) else len(output)]
        name = match.group(1).strip()

        def value(pattern: str, default: str = "") -> str:
            found = re.search(pattern, block, re.MULTILINE)
            return found.group(1).strip() if found else default

        hosts = {
            int(host.group(1)): host.group(3).strip()
            for host in re.finditer(r"^\s*Host (\d+) \((paired|unpaired)\):\s*(.*)$", block, re.MULTILINE)
            if host.group(2) == "paired"
        }
        current_raw = value(r"^\s*Change Host\s+:\s*(\d+):", "0")
        battery = value(r"^\s*Battery:\s*([^,\.]+)", "")
        device = {
            "name": name,
            "kind": value(r"^\s*Kind\s+:\s*(.+)$"),
            "unitId": value(r"^\s*Unit ID:\s*([0-9A-Fa-f]+)$").upper(),
            "modelId": value(r"^\s*Model ID:\s*(\S+)$"),
            "currentChannel": int(current_raw) if current_raw.isdigit() else 0,
            "hosts": hosts,
            "battery": battery,
            "hasChangeHost": "CHANGE HOST" in block,
            "hasHostSwitchKeys": "Host Switch Channel 1" in block,
        }
        if not any(existing["unitId"] == device["unitId"] and device["unitId"] for existing in devices):
            devices.append(device)
    return devices


def pick_device(devices: list[dict[str, Any]], selector: str | None, kind: str) -> dict[str, Any]:
    candidates = [
        device
        for device in devices
        if device["hasChangeHost"]
        and (device["hasHostSwitchKeys"] if kind == "keyboard" else device["kind"].lower() == "mouse")
    ]
    if selector:
        wanted = selector.casefold()
        candidates = [
            device
            for device in candidates
            if wanted in {device["name"].casefold(), device["unitId"].casefold(), device["modelId"].casefold()}
            or wanted in device["name"].casefold()
        ]
    if not candidates:
        suffix = f" matching {selector!r}" if selector else ""
        raise EasySwitchError(f"No compatible Logitech {kind}{suffix} was found")
    if len(candidates) > 1 and not selector:
        names = ", ".join(device["name"] for device in candidates)
        raise EasySwitchError(f"Multiple compatible {kind}s found ({names}); select one explicitly")
    return candidates[0]


def build_state(keyboard: dict[str, Any], mouse: dict[str, Any]) -> dict[str, Any]:
    mouse_hosts_by_name = {name: channel for channel, name in mouse["hosts"].items() if name}
    mappings = []
    for keyboard_channel, host_name in sorted(keyboard["hosts"].items()):
        if not host_name:
            continue
        if host_name not in mouse_hosts_by_name:
            raise EasySwitchError(
                f"Mouse has no paired host named {host_name!r}; pair both devices to the same computers first"
            )
        mappings.append(
            {
                "keyboardChannel": keyboard_channel,
                "mouseChannel": mouse_hosts_by_name[host_name],
                "host": host_name,
            }
        )
    if not mappings:
        raise EasySwitchError("The keyboard and mouse have no matching paired hosts")
    current_keyboard_channel = max(0, keyboard.get("currentChannel", 0) - 1)
    current_mapping = next(
        (mapping for mapping in mappings if mapping["keyboardChannel"] == current_keyboard_channel),
        None,
    )
    return {
        "schemaVersion": 1,
        "keyboard": {key: keyboard[key] for key in ("name", "unitId", "modelId")},
        "mouse": {key: mouse[key] for key in ("name", "unitId", "modelId")},
        "localHost": current_mapping["host"] if current_mapping else "",
        "mappings": mappings,
    }


def yaml_block(state: dict[str, Any]) -> str:
    keyboard_id = state["keyboard"]["unitId"]
    mouse_id = state["mouse"]["unitId"]
    documents = []
    for mapping in state["mappings"]:
        keyboard_channel = mapping["keyboardChannel"]
        mouse_channel = mapping["mouseChannel"]
        host = mapping["host"]
        documents.append(
            "\n".join(
                [
                    "%YAML 1.3",
                    "---",
                    f"# Keyboard channel {keyboard_channel + 1} -> mouse channel {mouse_channel + 1} ({host})",
                    "- Feature: CHANGE HOST",
                    f"- Device: {keyboard_id}",
                    f"- TestBytes: [1, 2, {keyboard_channel}, {keyboard_channel}]",
                    f"- Set: [{mouse_id}, change-host, {mouse_channel}]",
                    "...",
                ]
            )
        )
    return BEGIN_MARKER + "\n" + "\n".join(documents) + "\n" + END_MARKER


def replace_managed_block(existing: str, block: str) -> str:
    pattern = re.compile(re.escape(BEGIN_MARKER) + r".*?" + re.escape(END_MARKER), re.DOTALL)
    if pattern.search(existing):
        return pattern.sub(block, existing).rstrip() + "\n"
    prefix = existing.rstrip()
    return (prefix + "\n" if prefix else "") + block + "\n"


def configure(keyboard_selector: str | None, mouse_selector: str | None) -> dict[str, Any]:
    was_running = process_running()
    if was_running:
        stop_solaar()
    try:
        devices = parse_devices(solaar_show())
        keyboard = pick_device(devices, keyboard_selector, "keyboard")
        mouse = pick_device(devices, mouse_selector, "mouse")
        state = build_state(keyboard, mouse)
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        existing = RULES_FILE.read_text() if RULES_FILE.exists() else ""
        RULES_FILE.write_text(replace_managed_block(existing, yaml_block(state)))
        STATE_FILE.write_text(json.dumps(state, indent=2) + "\n")
        return state
    finally:
        if was_running:
            start_solaar()


def remove_configuration() -> dict[str, Any]:
    changed = False
    if RULES_FILE.exists():
        existing = RULES_FILE.read_text()
        pattern = re.compile(
            r"(?:^|\n)" + re.escape(BEGIN_MARKER) + r".*?" + re.escape(END_MARKER) + r"(?:\n|$)",
            re.DOTALL,
        )
        cleaned, count = pattern.subn("\n", existing)
        if count:
            RULES_FILE.write_text(cleaned.strip() + ("\n" if cleaned.strip() else ""))
            changed = True
    if STATE_FILE.exists():
        STATE_FILE.unlink()
        changed = True
    return {"removed": changed}


def load_state() -> dict[str, Any]:
    if not STATE_FILE.exists():
        raise EasySwitchError(f"Not configured; run {Path(__file__).name} configure")
    try:
        return json.loads(STATE_FILE.read_text())
    except (OSError, json.JSONDecodeError) as error:
        raise EasySwitchError(f"Could not read {STATE_FILE}: {error}") from error


def solaar_pids() -> list[int]:
    result = subprocess.run(
        ["pgrep", "-f", r"^/usr/bin/python.* /usr/bin/solaar --window=(hide|show)$"],
        text=True,
        capture_output=True,
    )
    return [int(pid) for pid in result.stdout.split() if pid.isdigit()] if result.returncode == 0 else []


def process_running() -> bool:
    return bool(solaar_pids())


def stop_solaar() -> None:
    for pid in solaar_pids():
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    deadline = time.monotonic() + 5
    while process_running() and time.monotonic() < deadline:
        time.sleep(0.1)
    if process_running():
        raise EasySwitchError("Could not stop the running Solaar process")


def start_solaar() -> None:
    if process_running() or not shutil.which("solaar"):
        return
    with open(os.devnull, "wb") as devnull:
        subprocess.Popen(
            ["solaar", "--window=hide"],
            stdin=devnull,
            stdout=devnull,
            stderr=devnull,
            start_new_session=True,
        )


def status() -> dict[str, Any]:
    result: dict[str, Any] = {
        "installed": shutil.which("solaar") is not None,
        "configured": STATE_FILE.exists(),
        "running": process_running(),
        "online": False,
        "error": "",
        "hosts": [],
    }
    try:
        state = load_state()
        result.update(state)
        result["online"] = result["running"]
        result["keyboard"].update({"battery": ""})
        result["mouse"].update({"battery": ""})
        local_host = state.get("localHost") or os.uname().nodename
        result["localHost"] = local_host
        result["hosts"] = [
            {**mapping, "active": result["running"] and mapping["host"] == local_host}
            for mapping in state["mappings"]
        ]
    except EasySwitchError as error:
        result["error"] = str(error)
    return result


def switch_host(channel: int) -> dict[str, Any]:
    state = load_state()
    mapping = next((item for item in state["mappings"] if item["keyboardChannel"] + 1 == channel), None)
    if not mapping:
        raise EasySwitchError(f"Keyboard channel {channel} is not configured")
    was_running = process_running()
    if was_running:
        stop_solaar()
    try:
        # Move the mouse first; changing the keyboard disconnects this host immediately.
        run("solaar", "config", state["mouse"]["name"], "change-host", str(mapping["mouseChannel"] + 1))
        run("solaar", "config", state["keyboard"]["name"], "change-host", str(channel))
        return mapping
    finally:
        if was_running:
            start_solaar()


def emit(value: Any, as_json: bool) -> None:
    if as_json:
        print(json.dumps(value, separators=(",", ":")))
    else:
        print(json.dumps(value, indent=2))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    configure_parser = subparsers.add_parser("configure", help="discover devices and write Solaar rules")
    configure_parser.add_argument("--keyboard", help="keyboard name, unit ID, or model ID")
    configure_parser.add_argument("--mouse", help="mouse name, unit ID, or model ID")
    configure_parser.add_argument("--json", action="store_true")
    status_parser = subparsers.add_parser("status", help="print current status")
    status_parser.add_argument("--json", action="store_true")
    remove_parser = subparsers.add_parser("remove", help="remove rules managed by this plugin")
    remove_parser.add_argument("--json", action="store_true")
    switch_parser = subparsers.add_parser("switch", help="switch both devices to a keyboard channel")
    switch_parser.add_argument("channel", type=int, choices=(1, 2, 3))
    switch_parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "configure":
            emit(configure(args.keyboard, args.mouse), args.json)
        elif args.command == "status":
            emit(status(), args.json)
        elif args.command == "remove":
            emit(remove_configuration(), args.json)
        else:
            emit(switch_host(args.channel), args.json)
        return 0
    except EasySwitchError as error:
        if getattr(args, "json", False):
            print(json.dumps({"error": str(error)}, separators=(",", ":")))
        else:
            print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
