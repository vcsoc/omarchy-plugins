#!/usr/bin/env python3
"""Radio Browser client and small mpv controller for Global Radio."""

from __future__ import annotations

import argparse
import ipaddress
import json
import os
from pathlib import Path
import random
import socket
import subprocess
import sys
import time
from typing import Any
from urllib.parse import quote, urlencode, urlparse
from urllib.request import Request, urlopen

APP = "global-radio"
API = "https://all.api.radio-browser.info/json"
USER_AGENT = "GlobalRadio/1.0"
CACHE_DIR = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / APP
DATA_DIR = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / APP
RUNTIME_DIR = Path(os.environ.get("XDG_RUNTIME_DIR", f"/tmp/{os.getuid()}")) / APP
STATE_FILE = DATA_DIR / "state.json"
STATUS_FILE = RUNTIME_DIR / "status.json"
SOCKET_FILE = RUNTIME_DIR / "mpv.sock"
LOG_FILE = RUNTIME_DIR / "mpv.log"
MAX_RESPONSE = 16 * 1024 * 1024


class RadioError(RuntimeError):
    pass


def atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    temporary.replace(path)


def load_state() -> dict[str, Any]:
    default = {"favorites": [], "history": [], "volume": 70, "muted": False, "station": None}
    try:
        value = json.loads(STATE_FILE.read_text())
        if isinstance(value, dict):
            default.update(value)
    except (OSError, json.JSONDecodeError):
        pass
    return default


def clean_text(value: Any, maximum: int = 160) -> str:
    return " ".join(str(value or "").split())[:maximum]


def normalize(row: dict[str, Any]) -> dict[str, Any]:
    def number(name: str) -> float | None:
        try:
            value = float(row.get(name))
            return value if value == value else None
        except (TypeError, ValueError):
            return None

    return {
        "uuid": clean_text(row.get("stationuuid"), 80),
        "name": clean_text(row.get("name")) or "Unnamed station",
        "url": clean_text(row.get("url_resolved") or row.get("url"), 2048),
        "homepage": clean_text(row.get("homepage"), 1024),
        "favicon": clean_text(row.get("favicon"), 1024),
        "country": clean_text(row.get("country"), 80),
        "countryCode": clean_text(row.get("countrycode"), 3).upper(),
        "state": clean_text(row.get("state"), 80),
        "language": clean_text(row.get("language"), 100),
        "tags": clean_text(row.get("tags"), 200),
        "codec": clean_text(row.get("codec"), 20),
        "bitrate": int(number("bitrate") or 0),
        "votes": int(number("votes") or 0),
        "latitude": number("geo_lat"),
        "longitude": number("geo_long"),
    }


def api_get(path: str, parameters: dict[str, Any], cache_key: str, max_age: int = 1800) -> Any:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache = CACHE_DIR / f"{cache_key}.json"
    if cache.exists() and time.time() - cache.stat().st_mtime < max_age:
        try:
            return json.loads(cache.read_text())
        except (OSError, json.JSONDecodeError):
            pass
    url = f"{API}/{path}?{urlencode(parameters)}"
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urlopen(request, timeout=12) as response:
            raw = response.read(MAX_RESPONSE + 1)
        if len(raw) > MAX_RESPONSE:
            raise RadioError("Directory response was too large")
        value = json.loads(raw)
        atomic_json(cache, value)
        return value
    except Exception as error:
        if cache.exists():
            try:
                return json.loads(cache.read_text())
            except (OSError, json.JSONDecodeError):
                pass
        raise RadioError(f"Radio directory unavailable: {error}") from error


def stations(mode: str, query: str, limit: int) -> list[dict[str, Any]]:
    maximum = 4000 if mode == "world" else 300
    limit = max(1, min(limit, maximum))
    common = {"hidebroken": "true", "limit": limit}
    if mode == "world":
        path = "stations/search"
        common.update({"has_geo_info": "true", "order": "clickcount", "reverse": "true"})
        key = "world-" + str(limit)
        age = 21600
    elif mode == "search":
        path = "stations/search"
        common.update({"name": query, "order": "votes", "reverse": "true"})
        key = "search-" + str(abs(hash(query.casefold()))) + "-" + str(limit)
        age = 600
    elif mode == "country":
        path = "stations/bycountrycodeexact/" + quote(query.upper())
        common.update({"order": "votes", "reverse": "true"})
        key = "country-" + query.upper() + "-" + str(limit)
        age = 3600
    else:
        path = "stations/topvote/" + str(limit)
        common.update({"order": "votes", "reverse": "true"})
        key = "popular-" + str(limit)
        age = 1800
    rows = api_get(path, common, key, age)
    output = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        station = normalize(row)
        if station["uuid"] and station["url"]:
            output.append(station)
    return output[:limit]


def countries() -> list[dict[str, Any]]:
    rows = api_get("countries", {"order": "stationcount", "reverse": "true", "hidebroken": "true"}, "countries", 86400)
    result = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        code = clean_text(row.get("iso_3166_1"), 3).upper()
        name = clean_text(row.get("name"), 80)
        count = int(row.get("stationcount") or 0)
        if code and name and count:
            result.append({"code": code, "name": name, "count": count})
    return result[:250]


def validate_stream(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise RadioError("Only HTTP and HTTPS radio streams are supported")
    try:
        addresses = socket.getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
    except OSError as error:
        raise RadioError(f"Could not resolve stream host: {error}") from error
    for address in addresses:
        ip = ipaddress.ip_address(address[4][0])
        if not ip.is_global:
            raise RadioError("Refusing a stream that resolves to a local or private address")
    return url


def mpv_command(command: list[Any], expect_reply: bool = False) -> Any:
    if not SOCKET_FILE.exists():
        raise RadioError("Radio player is not running")
    request = json.dumps({"command": command}) + "\n"
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(2)
            client.connect(str(SOCKET_FILE))
            client.sendall(request.encode())
            if not expect_reply:
                return None
            data = b""
            while b"\n" not in data and len(data) < 65536:
                data += client.recv(4096)
        response = json.loads(data.splitlines()[0])
        if response.get("error") != "success":
            raise RadioError(str(response.get("error", "mpv command failed")))
        return response.get("data")
    except (OSError, json.JSONDecodeError) as error:
        raise RadioError(f"Could not control mpv: {error}") from error


def player_alive() -> bool:
    if not SOCKET_FILE.exists():
        return False
    try:
        mpv_command(["get_property", "idle-active"], True)
        return True
    except RadioError:
        try:
            SOCKET_FILE.unlink()
        except OSError:
            pass
        return False


def start_player(volume: int) -> None:
    if player_alive():
        return
    if not shutil_which("mpv"):
        raise RadioError("mpv is not installed")
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    try:
        SOCKET_FILE.unlink()
    except OSError:
        pass
    log = open(LOG_FILE, "ab", buffering=0)
    subprocess.Popen(
        [
            "mpv", "--no-video", "--idle=yes", "--really-quiet", "--no-terminal",
            f"--input-ipc-server={SOCKET_FILE}", f"--volume={max(0, min(100, volume))}",
            "--force-window=no",
        ],
        stdin=subprocess.DEVNULL,
        stdout=log,
        stderr=log,
        start_new_session=True,
    )
    deadline = time.monotonic() + 4
    while not SOCKET_FILE.exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    if not SOCKET_FILE.exists():
        raise RadioError("mpv did not create its control socket")


def shutil_which(command: str) -> str | None:
    for directory in os.environ.get("PATH", "").split(os.pathsep):
        candidate = Path(directory) / command
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


def save_station(station: dict[str, Any]) -> None:
    state = load_state()
    state["station"] = station
    history = [item for item in state.get("history", []) if item.get("uuid") != station["uuid"]]
    state["history"] = ([station] + history)[:50]
    atomic_json(STATE_FILE, state)


def play(station: dict[str, Any]) -> dict[str, Any]:
    if not station.get("uuid") or not station.get("url"):
        raise RadioError("Station data is incomplete")
    station = {key: station.get(key) for key in normalize({}).keys()} | station
    station["url"] = validate_stream(str(station["url"]))
    state = load_state()
    start_player(int(state.get("volume", 70)))
    mpv_command(["loadfile", station["url"], "replace"])
    mpv_command(["set_property", "pause", False])
    mpv_command(["set_property", "mute", bool(state.get("muted", False))])
    save_station(station)
    if station.get("uuid"):
        try:
            api_get("url/" + quote(station["uuid"]), {}, "click-" + station["uuid"], 0)
        except RadioError:
            pass
    return station


def status() -> dict[str, Any]:
    state = load_state()
    running = player_alive()
    paused = False
    muted = bool(state.get("muted", False))
    title = ""
    volume = int(state.get("volume", 70))
    if running:
        try:
            paused = bool(mpv_command(["get_property", "pause"], True))
            muted = bool(mpv_command(["get_property", "mute"], True))
            volume = round(float(mpv_command(["get_property", "volume"], True)))
            title = clean_text(mpv_command(["get_property", "media-title"], True))
        except (RadioError, TypeError, ValueError):
            pass
    result = {"running": running, "paused": paused, "muted": muted, "volume": volume, "title": title, "station": state.get("station")}
    atomic_json(STATUS_FILE, result)
    return result


def control(action: str, value: int | None) -> dict[str, Any]:
    state = load_state()
    if action == "stop":
        if player_alive():
            mpv_command(["quit"])
        try:
            SOCKET_FILE.unlink()
        except OSError:
            pass
    elif action == "toggle":
        mpv_command(["cycle", "pause"])
    elif action == "mute":
        muted = not bool(state.get("muted", False))
        if player_alive():
            mpv_command(["set_property", "mute", muted])
        state["muted"] = muted
        atomic_json(STATE_FILE, state)
    elif action == "volume":
        volume = max(0, min(100, int(value if value is not None else 70)))
        state["volume"] = volume
        atomic_json(STATE_FILE, state)
        if player_alive():
            mpv_command(["set_property", "volume", volume])
    return status()


def hyprctl_json(kind: str) -> list[dict[str, Any]]:
    try:
        completed = subprocess.run(
            ["hyprctl", "-j", kind], check=True, capture_output=True, text=True, timeout=3
        )
        value = json.loads(completed.stdout)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as error:
        raise RadioError(f"Could not query Hyprland: {error}")
    return value if isinstance(value, list) else []


def global_radio_client(wait: bool = False) -> dict[str, Any] | None:
    attempts = 8 if wait else 1
    for attempt in range(attempts):
        clients = hyprctl_json("clients")
        for client in clients:
            if client.get("title") == "Global Radio" and client.get("mapped", True):
                return client
        if attempt + 1 < attempts:
            time.sleep(0.15)
    return None


def dispatch_hyprland(expression: str) -> None:
    try:
        subprocess.run(["hyprctl", "dispatch", expression], check=True,
                       capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.SubprocessError) as error:
        raise RadioError(f"Could not position window: {error}")


def monitor_for_client(client: dict[str, Any], monitors: list[dict[str, Any]]) -> dict[str, Any] | None:
    at = client.get("at", [0, 0])
    size = client.get("size", [0, 0])
    center_x = int(at[0]) + int(size[0]) // 2
    center_y = int(at[1]) + int(size[1]) // 2
    for monitor in monitors:
        left, top = int(monitor.get("x", 0)), int(monitor.get("y", 0))
        right = left + int(monitor.get("width", 0))
        bottom = top + int(monitor.get("height", 0))
        if left <= center_x < right and top <= center_y < bottom:
            return monitor
    return None


def window_geometry(action: str) -> dict[str, Any]:
    if action not in {"capture", "restore"}:
        raise RadioError("Window geometry action is invalid")
    state = load_state()
    client = global_radio_client(wait=True)
    if not client:
        raise RadioError("Global Radio window was not found")
    monitors = hyprctl_json("monitors")
    if action == "capture":
        # Hyprland monitor IDs can be renumbered while outputs are changing.
        # Determine the output from the window's actual coordinates instead.
        monitor = monitor_for_client(client, monitors)
        at = client.get("at", [0, 0])
        size = client.get("size", [1200, 800])
        value = {
            "screen": monitor.get("name", "") if monitor else "",
            "x": max(0, int(at[0]) - int(monitor.get("x", 0) if monitor else 0)),
            "y": max(0, int(at[1]) - int(monitor.get("y", 0) if monitor else 0)),
            "width": int(size[0]),
            "height": int(size[1]),
        }
        if state.get("window") != value:
            state["window"] = value
            atomic_json(STATE_FILE, state)
        return value

    saved = state.get("window", {}) if isinstance(state.get("window"), dict) else {}
    target = next((item for item in monitors if item.get("name") == saved.get("screen")), None)
    if not target and monitors:
        target = next((item for item in monitors if str(item.get("name", "")).startswith("eDP")), monitors[0])
    if not target:
        return {}
    current_size = client.get("size", [1200, 800])
    width = max(820, min(int(target.get("width", 1200)) - 40, int(saved.get("width", current_size[0]))))
    height = max(620, min(int(target.get("height", 800)) - 40, int(saved.get("height", current_size[1]))))
    if saved.get("screen") == target.get("name"):
        x = int(target.get("x", 0)) + int(saved.get("x", 0))
        y = int(target.get("y", 0)) + int(saved.get("y", 0))
    else:
        x = int(target.get("x", 0)) + max(0, (int(target.get("width", width)) - width) // 2)
        y = int(target.get("y", 0)) + max(0, (int(target.get("height", height)) - height) // 2)
    x = max(int(target.get("x", 0)), min(int(target.get("x", 0)) + int(target.get("width", width)) - width, x))
    y = max(int(target.get("y", 0)), min(int(target.get("y", 0)) + int(target.get("height", height)) - height, y))
    address = str(client.get("address", ""))
    dispatch_hyprland(f'hl.dsp.focus({{ window = "address:{address}" }})')
    dispatch_hyprland(f"hl.dsp.window.resize({{ x = {width}, y = {height} }})")
    dispatch_hyprland(f"hl.dsp.window.move({{ x = {x}, y = {y} }})")
    return {"screen": target.get("name", ""), "x": x, "y": y, "width": width, "height": height}


def window_position(value: dict[str, Any] | None = None) -> dict[str, Any]:
    state = load_state()
    if value is not None:
        screen = clean_text(value.get("screen"), 160)
        try:
            x = max(0, int(value.get("x", 0)))
            y = max(0, int(value.get("y", 0)))
        except (TypeError, ValueError):
            raise RadioError("Window position is invalid")
        window = {"screen": screen, "x": x, "y": y}
        if value.get("width") is not None:
            try:
                window["width"] = max(640, min(1600, int(value["width"])))
            except (TypeError, ValueError):
                raise RadioError("Window width is invalid")
        if value.get("height") is not None:
            try:
                window["height"] = max(560, min(1400, int(value["height"])))
            except (TypeError, ValueError):
                raise RadioError("Window height is invalid")
        state["window"] = window
        atomic_json(STATE_FILE, state)
    saved = state.get("window", {})
    return saved if isinstance(saved, dict) else {}


def favorites(toggle: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    state = load_state()
    rows = state.get("favorites", []) if isinstance(state.get("favorites"), list) else []
    if toggle:
        uuid = toggle.get("uuid")
        if any(row.get("uuid") == uuid for row in rows):
            rows = [row for row in rows if row.get("uuid") != uuid]
        else:
            rows = ([toggle] + rows)[:100]
        state["favorites"] = rows
        atomic_json(STATE_FILE, state)
    return rows


def output(value: Any) -> None:
    print(json.dumps(value, ensure_ascii=False, separators=(",", ":")))


def main() -> int:
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    fetch = commands.add_parser("fetch")
    fetch.add_argument("mode", choices=("popular", "search", "country", "world"))
    fetch.add_argument("query", nargs="?", default="")
    fetch.add_argument("--limit", type=int, default=150)
    commands.add_parser("countries")
    play_parser = commands.add_parser("play")
    play_parser.add_argument("station_json")
    control_parser = commands.add_parser("control")
    control_parser.add_argument("action", choices=("toggle", "stop", "mute", "volume"))
    control_parser.add_argument("value", nargs="?", type=int)
    favorites_parser = commands.add_parser("favorites")
    favorites_parser.add_argument("station_json", nargs="?")
    position_parser = commands.add_parser("window-position")
    position_parser.add_argument("position_json", nargs="?")
    geometry_parser = commands.add_parser("window-geometry")
    geometry_parser.add_argument("action", choices=("capture", "restore"))
    commands.add_parser("history")
    commands.add_parser("status")
    args = parser.parse_args()
    try:
        if args.command == "fetch":
            output(stations(args.mode, args.query, args.limit))
        elif args.command == "countries":
            output(countries())
        elif args.command == "play":
            output(play(json.loads(args.station_json)))
        elif args.command == "control":
            output(control(args.action, args.value))
        elif args.command == "favorites":
            output(favorites(json.loads(args.station_json) if args.station_json else None))
        elif args.command == "window-position":
            output(window_position(json.loads(args.position_json) if args.position_json else None))
        elif args.command == "window-geometry":
            output(window_geometry(args.action))
        elif args.command == "history":
            output(load_state().get("history", []))
        else:
            output(status())
        return 0
    except (RadioError, json.JSONDecodeError) as error:
        output({"error": str(error)})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
