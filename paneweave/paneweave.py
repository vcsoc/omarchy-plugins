#!/usr/bin/env python3
"""Paneweave: dependency-free Hyprland window zoning for Omarchy."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from contextvars import ContextVar
from typing import Any

APP_ID = "paneweave"
DEFAULT_GAP = 8
DEFAULT_EDGE_MARGIN = 8
STATE_DIR = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / APP_ID
SNAPSHOTS = STATE_DIR / "snapshots.json"
SETTINGS = STATE_DIR / "settings.json"
WORKSPACE_LAYOUTS = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "omarchy/workspace-layouts"
LAYOUTS = ("columns", "rows", "grid", "main-left", "main-right")
TARGET = ContextVar("paneweave_target", default=None)


class HyprError(RuntimeError):
    pass


def hypr_json(command: str) -> Any:
    try:
        result = subprocess.run(
            ["hyprctl", "-j", command], check=True, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        return json.loads(result.stdout)
    except (OSError, subprocess.CalledProcessError, json.JSONDecodeError) as error:
        raise HyprError(f"hyprctl {command} failed: {error}") from error


def dispatch(name: str, argument: str = "") -> None:
    """Call Hyprland's current Lua dispatcher API.

    Omarchy's Hyprland 0.56+ no longer accepts legacy dispatcher names through
    ``hyprctl dispatch``; it expects an ``hl.dsp`` expression instead.
    """
    target = json.dumps(argument)
    if name == "focuswindow":
        expression = f"hl.dsp.focus({{window={target}}})"
    elif name in ("setfloating", "settiled", "togglefloating"):
        action = {"setfloating": "enable", "settiled": "disable", "togglefloating": "toggle"}[name]
        expression = f"hl.dsp.window.float({{action={json.dumps(action)},window={target}}})"
    elif name in ("resizewindowpixel", "movewindowpixel"):
        match = re.fullmatch(r"exact (-?\d+) (-?\d+),(.+)", argument)
        if not match:
            raise HyprError(f"invalid {name} arguments")
        x, y, window = match.groups()
        method = "resize" if name == "resizewindowpixel" else "move"
        expression = f"hl.dsp.window.{method}({{x={x},y={y},window={json.dumps(window)}}})"
    elif name == "movewindow" and not argument:
        expression = "hl.dsp.window.drag()"
    elif name == "togglegroup" and not argument:
        expression = "hl.dsp.group.toggle()"
    else:
        raise HyprError(f"unsupported dispatcher: {name}")

    result = subprocess.run(
        ["hyprctl", "--quiet", "dispatch", expression], text=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise HyprError(detail or f"dispatcher {name} failed")


def eval_lua(code: str) -> None:
    result = subprocess.run(
        ["hyprctl", "eval", code], text=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise HyprError(detail or "compositor action failed")


def dispatch_many(expressions: list[str], *, preserve_cursor: bool = False) -> None:
    """Batch operations; optionally suppress cursor warps for this transaction only."""
    if not expressions:
        return
    code = "; ".join(f'do local r=hl.dispatch({expression}); if type(r)=="table" and r.ok==false then error(r.error or "Dispatcher failed") end end' for expression in expressions)
    if preserve_cursor:
        # One synchronous Lua transaction: no pointer round-trip or snap-back,
        # and the user's setting is restored even when a dispatcher fails.
        code = ('local previous=hl.get_config("cursor.no_warps"); '
                'assert(type(previous)=="boolean", "Cannot read cursor warp preference"); '
                'local ok,err=pcall(function() '
                'hl.config({cursor={no_warps=true}}); ' + code + '; end); '
                'hl.config({cursor={no_warps=previous}}); '
                'if not ok then error(err) end')
    eval_lua(code)


def set_workspace_floating(action: str) -> None:
    """Set every active-workspace window's floating state explicitly."""
    if action not in ("enable", "disable"): raise ValueError("Use enable or disable, never toggle")
    quoted_action = json.dumps(action)
    eval_lua(
        "local ws=hl.get_active_workspace(); local targets={}; "
        "for _,w in ipairs(hl.get_workspace_windows(ws)) do "
        "targets[#targets+1]=\"address:\"..w.address; end; "
        "for _,target in ipairs(targets) do "
        f"hl.dispatch(hl.dsp.window.float({{action={quoted_action},window=target}})); "
        "end"
    )


def selector(window: dict[str, Any]) -> str:
    return f"address:{window['address']}"


def active_workspace() -> dict[str, Any]:
    target = TARGET.get()
    return target["workspace"] if target else hypr_json("activeworkspace")


def workspace_windows(monitor_name: str | None = None) -> list[dict[str, Any]]:
    workspace_id = selected_monitor(monitor_name).get("activeWorkspace", {}).get("id") if monitor_name else active_workspace().get("id")
    windows = [
        item for item in hypr_json("clients")
        if item.get("mapped", True)
        and not item.get("hidden", False)
        and item.get("workspace", {}).get("id") == workspace_id
    ]
    return sorted(windows, key=lambda item: (item.get("focusHistoryID", 999999), item["address"]))


def default_editor_zones() -> list[dict[str, float]]:
    return [
        {"x": 0.03, "y": 0.05, "w": 0.45, "h": 0.90},
        {"x": 0.52, "y": 0.05, "w": 0.45, "h": 0.90},
    ]


def load_base_settings() -> dict[str, Any]:
    defaults: dict[str, Any] = {"gap": DEFAULT_GAP, "edgeMargin": DEFAULT_EDGE_MARGIN, "workspaceModes": {}, "editorZones": default_editor_zones(), "monitorZones": {}}
    try:
        loaded = json.loads(SETTINGS.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            defaults.update(loaded)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        pass
    defaults["gap"] = max(0, min(32, int(defaults.get("gap", DEFAULT_GAP))))
    defaults["edgeMargin"] = max(0, min(32, int(defaults.get("edgeMargin", DEFAULT_EDGE_MARGIN))))
    if not isinstance(defaults.get("workspaceModes"), dict):
        defaults["workspaceModes"] = {}
    if not isinstance(defaults.get("editorZones"), list) or not defaults["editorZones"]:
        defaults["editorZones"] = default_editor_zones()
    if not isinstance(defaults.get("monitorZones"), dict):
        defaults["monitorZones"] = {}
    if defaults.get("changeScope") not in ("workspace", "all"):
        defaults["changeScope"] = "workspace"
    if not isinstance(defaults.get("workspaceProfiles"), dict):
        defaults["workspaceProfiles"] = {}
    return defaults


PROFILE_FIELDS = ("gap", "edgeMargin", "editorZones", "monitorZones", "gridRows", "gridColumns")


def settings_for_workspace(settings: dict[str, Any], workspace_id: int) -> dict[str, Any]:
    effective = dict(settings)
    if settings.get("changeScope") == "workspace":
        profile = settings.get("workspaceProfiles", {}).get(str(workspace_id), {})
        effective.update({key: profile[key] for key in PROFILE_FIELDS if key in profile})
    return effective


def load_settings() -> dict[str, Any]:
    settings = load_base_settings()
    target = TARGET.get()
    if target and settings["changeScope"] == "workspace":
        key = str(target["workspace"]["id"])
        settings = settings_for_workspace(settings, target["workspace"]["id"])
        settings["_workspaceKey"] = key
    return settings


def save_settings(settings: dict[str, Any]) -> None:
    if "_workspaceKey" in settings:
        base = load_base_settings()
        base["workspaceProfiles"][settings["_workspaceKey"]] = {key: settings[key] for key in PROFILE_FIELDS if key in settings}
        base["workspaceModes"] = settings["workspaceModes"]
        settings = base
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    temporary = SETTINGS.with_suffix(".tmp")
    temporary.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    temporary.replace(SETTINGS)


def configure_spacing(gap: int, edge_margin: int) -> dict[str, Any]:
    if not 0 <= gap <= 32 or not 0 <= edge_margin <= 32:
        raise ValueError("gap and edge margin must be between 0 and 32")
    settings = load_settings()
    settings.update({"gap": gap, "edgeMargin": edge_margin})
    save_settings(settings)
    return {"ok": True, "gap": gap, "edgeMargin": edge_margin}


def record_mode(mode: str, label: str, workspace_id: int | None = None, **details: Any) -> None:
    settings = load_settings()
    if workspace_id is None:
        workspace_id = active_workspace().get("id", "")
    settings["workspaceModes"][str(workspace_id)] = {"mode": mode, "label": label, **details}
    if "rows" in details and "columns" in details:
        settings.update(gridRows=details["rows"], gridColumns=details["columns"])
    save_settings(settings)


def selected_monitor(name: str | None = None) -> dict[str, Any]:
    monitors = hypr_json("monitors")
    monitor = next((item for item in monitors if name and item.get("name") == name), None)
    if monitor is None and name:
        raise HyprError(f"monitor not found: {name}")
    monitor = monitor or next((item for item in monitors if item.get("focused")), None)
    if monitor is None:
        raise HyprError("no focused monitor")
    target = TARGET.get()
    if target and target["monitor"] == monitor.get("name"):
        monitor = {**monitor, "activeWorkspace": target["workspace"]}
    return monitor


def work_area(edge_margin: int | None = None, monitor_name: str | None = None) -> tuple[int, int, int, int]:
    monitor = selected_monitor(monitor_name)
    left, top, right, bottom = (monitor.get("reserved") or [0, 0, 0, 0])
    scale = float(monitor.get("scale") or 1)
    width = round(float(monitor["width"]) / scale)
    height = round(float(monitor["height"]) / scale)
    # Keep an outer margin inside the compositor's exclusive area. This avoids
    # touching or visually slipping beneath bars and reserved shell surfaces.
    margin = load_settings()["edgeMargin"] if edge_margin is None else edge_margin
    return (
        int(monitor["x"] + left + margin),
        int(monitor["y"] + top + margin),
        int(width - left - right - margin * 2),
        int(height - top - bottom - margin * 2),
    )


def split_span(origin: int, length: int, count: int, gap: int) -> list[tuple[int, int]]:
    """Split a span without accumulating rounding error."""
    if count < 1:
        return []
    available = max(count, length - gap * (count - 1))
    edges = [round(index * available / count) for index in range(count + 1)]
    return [(origin + edges[i] + gap * i, edges[i + 1] - edges[i]) for i in range(count)]


def grid_rectangles(rows: int, columns: int, count: int, area: tuple[int, int, int, int], gap: int = 8) -> list[tuple[int, int, int, int]]:
    if rows < 1 or columns < 1:
        raise ValueError("rows and columns must be positive")
    x, y, width, height = area
    xs = split_span(x, width, columns, gap)
    ys = split_span(y, height, rows, gap)
    cells = [(px, py, pw, ph) for py, ph in ys for px, pw in xs]
    if count <= len(cells):
        return cells[:count]
    # Extra apps share zones, which intentionally permits overlapping stacks.
    return (cells * math.ceil(count / len(cells)))[:count]


def preset_rectangles(layout: str, count: int, area: tuple[int, int, int, int], gap: int = 8) -> list[tuple[int, int, int, int]]:
    if count < 1:
        return []
    x, y, width, height = area
    if layout == "columns":
        return [(px, y, pw, height) for px, pw in split_span(x, width, count, gap)]
    if layout == "rows":
        return [(x, py, width, ph) for py, ph in split_span(y, height, count, gap)]
    if layout == "grid":
        columns = math.ceil(math.sqrt(count))
        rows = math.ceil(count / columns)
        return grid_rectangles(rows, columns, count, area, gap)
    if layout in ("main-left", "main-right"):
        if count == 1:
            return [(x, y, width, height)]
        main_width = round((width - gap) * 2 / 3)
        side_width = width - gap - main_width
        if layout == "main-left":
            main_x, side_x = x, x + main_width + gap
        else:
            side_x, main_x = x, x + side_width + gap
        sides = [(side_x, py, side_width, ph) for py, ph in split_span(y, height, count - 1, gap)]
        return [(main_x, y, main_width, height), *sides]
    raise ValueError(f"unknown layout: {layout}")


def placement_expressions(window: dict[str, Any], rectangle: tuple[int, int, int, int]) -> list[str]:
    target = selector(window)
    quoted = json.dumps(target)
    x, y, width, height = rectangle
    expressions = []
    if not window.get("floating"):
        expressions.append(f"hl.dsp.window.float({{action=\"enable\",window={quoted}}})")
    expressions.extend([
        f"hl.dsp.window.resize({{x={max(80, width)},y={max(60, height)},window={quoted}}})",
        f"hl.dsp.window.move({{x={x},y={y},window={quoted}}})",
    ])
    return expressions


def place_many(windows: list[dict[str, Any]], rectangles: list[tuple[int, int, int, int]]) -> None:
    expressions = []
    for window, rectangle in zip(windows, rectangles):
        expressions.extend(placement_expressions(window, rectangle))
    dispatch_many(expressions)


def place(window: dict[str, Any], rectangle: tuple[int, int, int, int]) -> None:
    place_many([window], [rectangle])


def apply_layout(name: str, monitor_name: str | None = None) -> dict[str, Any]:
    settings = load_settings()
    monitor = selected_monitor(monitor_name)
    workspace_id = monitor.get("activeWorkspace", {}).get("id")
    windows = workspace_windows(monitor.get("name"))
    rectangles = preset_rectangles(name, len(windows), work_area(settings["edgeMargin"], monitor.get("name")), settings["gap"])
    place_many(windows, rectangles)
    label = name.replace("-", " ").title()
    record_mode("zoned", label, workspace_id, layout=name)
    return {"ok": True, "layout": name, "mode": "zoned", "modeLabel": label, "windows": len(windows)}


def normalize_editor_zones(value: Any) -> list[dict[str, float]]:
    if not isinstance(value, list) or not 1 <= len(value) <= 12:
        raise ValueError("a custom layout requires 1 to 12 zones")
    zones = []
    for item in value:
        if not isinstance(item, dict):
            raise ValueError("invalid custom zone")
        x = max(0.0, min(0.95, float(item.get("x", 0))))
        y = max(0.0, min(0.95, float(item.get("y", 0))))
        width = max(0.05, min(1.0 - x, float(item.get("w", 0.25))))
        height = max(0.05, min(1.0 - y, float(item.get("h", 0.25))))
        zones.append({"x": x, "y": y, "w": width, "h": height})
    return zones


def apply_custom_zones(zones_json: str, gap: int | None = None, edge_margin: int | None = None, monitor_name: str | None = None) -> dict[str, Any]:
    try:
        zones = normalize_editor_zones(json.loads(zones_json))
    except json.JSONDecodeError as error:
        raise ValueError("custom zones are not valid JSON") from error
    settings = load_settings()
    gap = settings["gap"] if gap is None else max(0, min(32, gap))
    edge_margin = settings["edgeMargin"] if edge_margin is None else max(0, min(32, edge_margin))
    monitor = selected_monitor(monitor_name)
    monitor_name = monitor.get("name")
    workspace_id = monitor.get("activeWorkspace", {}).get("id")
    settings.update({"gap": gap, "edgeMargin": edge_margin, "editorZones": zones})
    settings["monitorZones"][monitor_name] = zones
    save_settings(settings)
    x, y, width, height = work_area(edge_margin, monitor_name)
    inset = gap // 2
    rectangles = [(
        x + round(zone["x"] * width) + inset,
        y + round(zone["y"] * height) + inset,
        max(80, round(zone["w"] * width) - gap),
        max(60, round(zone["h"] * height) - gap),
    ) for zone in zones]
    windows = workspace_windows(monitor_name)
    assigned = (rectangles * math.ceil(len(windows) / len(rectangles)))[:len(windows)] if windows else []
    place_many(windows, assigned)
    record_mode("zoned", f"Custom zones ({len(zones)})", workspace_id, layout="custom", zones=len(zones))
    return {"ok": True, "layout": "custom", "mode": "zoned", "modeLabel": f"Custom zones ({len(zones)})", "zones": len(zones), "windows": len(windows)}


def apply_grid(rows: int, columns: int, gap: int | None = None, edge_margin: int | None = None, monitor_name: str | None = None) -> dict[str, Any]:
    if not 1 <= rows <= 6 or not 1 <= columns <= 6:
        raise ValueError("rows and columns must be between 1 and 6")
    settings = load_settings()
    gap = settings["gap"] if gap is None else gap
    edge_margin = settings["edgeMargin"] if edge_margin is None else edge_margin
    configure_spacing(gap, edge_margin)
    monitor = selected_monitor(monitor_name)
    workspace_id = monitor.get("activeWorkspace", {}).get("id")
    windows = workspace_windows(monitor.get("name"))
    rectangles = grid_rectangles(rows, columns, len(windows), work_area(edge_margin, monitor.get("name")), gap)
    place_many(windows, rectangles)
    label = f"Zoned {columns} × {rows}"
    record_mode("zoned", label, workspace_id, layout="custom-grid", rows=rows, columns=columns)
    return {"ok": True, "layout": "custom-grid", "mode": "zoned", "modeLabel": label, "rows": rows, "columns": columns, "gap": gap, "edgeMargin": edge_margin, "windows": len(windows)}


def set_monitor_workspace_floating(action: str, monitor_name: str | None = None) -> int | None:
    if action not in ("enable", "disable"): raise ValueError("Use enable or disable, never toggle")
    if monitor_name is None:
        set_workspace_floating(action)
        return None
    windows = workspace_windows(monitor_name)
    dispatch_many([
        f"hl.dsp.window.float({{action={json.dumps(action)},window={json.dumps(selector(window))}}})"
        for window in windows
    ])
    return len(windows)


def native_workspace_layout(workspace_id: int) -> str:
    workspace = next((item for item in hypr_json("workspaces") if item.get("id") == workspace_id), {})
    return workspace.get("tiledLayout", "unknown")


def verify_mode(workspace_id: int, floating: bool, layout: str | None = None) -> None:
    for attempt in range(6):
        windows = [w for w in hypr_json("clients") if w.get("mapped", True) and not w.get("hidden", False) and w.get("workspace", {}).get("id") == workspace_id]
        if all(bool(w.get("floating")) == floating for w in windows) and (layout is None or native_workspace_layout(workspace_id) == layout): return
        time.sleep(0.05)
    raise HyprError("Compositor did not confirm the requested mode; refresh before trying again")


def tile_workspace(monitor_name: str | None = None, layout: str = "dwindle") -> dict[str, Any]:
    if layout not in ("dwindle", "scrolling"): raise ValueError("Unsupported tiling layout")
    monitor = selected_monitor(monitor_name)
    workspace_id = int(monitor["activeWorkspace"]["id"])
    rule = f'hl.workspace_rule({{ workspace = "{workspace_id}", layout = "{layout}" }})'
    # This is the same per-workspace layout API and state location used by
    # Omarchy's Super+L toggle, but the choice here is explicit, not a toggle.
    if native_workspace_layout(workspace_id) != layout:
        eval_lua(rule)
    count = set_monitor_workspace_floating("disable", monitor["name"])
    verify_mode(workspace_id, False, layout)
    WORKSPACE_LAYOUTS.mkdir(parents=True, exist_ok=True)
    path = WORKSPACE_LAYOUTS / f"{workspace_id}.lua"
    text = rule + "\n"
    if not path.exists() or path.read_text() != text:
        temporary = path.with_suffix(".tmp"); temporary.write_text(text); temporary.replace(path)
    label = "Dwindle tiling" if layout == "dwindle" else "Scrolling tiling"
    record_mode(layout, label, workspace_id)
    return {"ok": True, "mode": layout, "modeLabel": label, "monitor": monitor["name"], "windows": count}


def float_workspace(monitor_name: str | None = None) -> dict[str, Any]:
    monitor = selected_monitor(monitor_name)
    count = set_monitor_workspace_floating("enable", monitor["name"])
    verify_mode(int(monitor["activeWorkspace"]["id"]), True)
    # Free mode supersedes the selected workspace's remembered zone label,
    # while preserving layouts configured on other displays.
    settings = load_settings()
    workspace_id = selected_monitor(monitor_name).get("activeWorkspace", {}).get("id") if monitor_name else active_workspace().get("id")
    settings["workspaceModes"].pop(str(workspace_id), None)
    save_settings(settings)
    return {"ok": True, "mode": "free", "modeLabel": "Free workspace", "monitor": monitor_name, "windows": count}


def scroll_focus(direction: str, monitor_name: str | None = None, workspace_id: int | None = None) -> dict[str, Any]:
    monitor = selected_monitor(monitor_name)
    if workspace_id is not None and monitor["activeWorkspace"]["id"] != workspace_id:
        raise HyprError("Workspace changed; refresh before scrolling navigation")
    if native_workspace_layout(monitor["activeWorkspace"]["id"]) != "scrolling":
        raise HyprError("Select Scrolling tiling before using scrolling navigation")
    windows = sorted([w for w in workspace_windows(monitor["name"]) if not w.get("floating")], key=lambda w: w.get("at", [0, 0])[0])
    if not windows: return {"ok": True, "modeLabel": "No tiled apps to focus"}
    current = hypr_json("activewindow").get("address")
    index = next((i for i, w in enumerate(windows) if w["address"] == current), -1 if direction == "right" else len(windows))
    index = max(0, min(len(windows) - 1, index + (1 if direction == "right" else -1)))
    dispatch("focuswindow", selector(windows[index]))
    return {"ok": True, "modeLabel": "Focused " + windows[index].get("title", "app")}


def rotate_placements(monitor_name: str | None = None) -> dict[str, Any]:
    """Rotate tiled slots and floating rectangles independently, preserving mode."""
    windows = sorted(workspace_windows(monitor_name), key=lambda item: (item.get("at", [0, 0])[1], item.get("at", [0, 0])[0]))
    tiled = [window for window in windows if not window.get("floating")]
    floating = [window for window in windows if window.get("floating")]
    expressions = [
        f"hl.dsp.window.swap({{window={json.dumps(selector(left))},target={json.dumps(selector(right))}}})"
        for left, right in zip(tiled, tiled[1:])
    ]
    if len(floating) > 1:
        rectangles = [(*item.get("at", [0, 0]), *item.get("size", [800, 600])) for item in floating]
        rectangles = rectangles[1:] + rectangles[:1]
        for window, rectangle in zip(floating, rectangles):
            expressions.extend(placement_expressions(window, tuple(int(value) for value in rectangle)))
    dispatch_many(expressions, preserve_cursor=True)
    return {"ok": True, "mode": "rotated", "windows": len(windows)}


def float_active() -> dict[str, Any]:
    window = hypr_json("activewindow")
    if not window or not window.get("address"):
        raise HyprError("no active window")
    dispatch("togglefloating", selector(window))
    return {"ok": True, "floating": not bool(window.get("floating"))}


def drag_window() -> dict[str, Any]:
    """Float the window below the pointer, then hand movement to Hyprland."""
    cursor = hypr_json("cursorpos")
    cx, cy = int(cursor["x"]), int(cursor["y"])
    candidates = []
    for window in hypr_json("clients"):
        if window.get("hidden") or not window.get("mapped", True):
            continue
        wx, wy = window.get("at", [0, 0])
        ww, wh = window.get("size", [0, 0])
        if wx <= cx < wx + ww and wy <= cy < wy + wh:
            candidates.append(window)
    if not candidates:
        raise HyprError("no window below pointer")
    window = min(candidates, key=lambda item: item.get("focusHistoryID", 999999))
    target = selector(window)
    dispatch("focuswindow", target)
    if not window.get("floating"):
        dispatch("setfloating", target)
    dispatch("focuswindow", target)
    dispatch("movewindow")
    return {"ok": True, "address": window["address"]}


def group_active() -> dict[str, Any]:
    dispatch("togglegroup")
    return {"ok": True, "mode": "stack-toggled"}


def load_snapshots() -> dict[str, Any]:
    try:
        value = json.loads(SNAPSHOTS.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}


def save_snapshot(name: str) -> dict[str, Any]:
    windows = workspace_windows()
    snapshots = load_snapshots()
    snapshots[name] = {
        "savedAt": int(time.time()),
        "windows": [{
            "stableId": window.get("stableId", ""),
            "class": window.get("class", ""),
            "title": window.get("title", ""),
            "at": window.get("at", [0, 0]),
            "size": window.get("size", [800, 600]),
            "floating": bool(window.get("floating")),
        } for window in windows],
    }
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    temporary = SNAPSHOTS.with_suffix(".tmp")
    temporary.write_text(json.dumps(snapshots, indent=2) + "\n", encoding="utf-8")
    temporary.replace(SNAPSHOTS)
    return {"ok": True, "snapshot": name, "windows": len(windows)}


def restore_snapshot(name: str) -> dict[str, Any]:
    saved = load_snapshots().get(name)
    if not saved:
        raise HyprError(f"snapshot not found: {name}")
    current = workspace_windows()
    unmatched = current[:]
    restored = 0
    for record in saved.get("windows", []):
        match = next((item for item in unmatched if record.get("stableId") and item.get("stableId") == record["stableId"]), None)
        if match is None:
            match = next((item for item in unmatched if item.get("class") == record.get("class") and item.get("title") == record.get("title")), None)
        if match is None:
            match = next((item for item in unmatched if item.get("class") == record.get("class")), None)
        if match is None:
            continue
        unmatched.remove(match)
        # Exact geometry requires floating; a saved tiled workspace can be
        # returned to automatic tiling with the separate Tile action.
        x, y = record.get("at", [0, 0])
        width, height = record.get("size", [800, 600])
        # Queue matches first so all compositor operations share one IPC call.
        record["_match"] = match
        restored += 1
    matched = [record for record in saved.get("windows", []) if "_match" in record]
    place_many(
        [record.pop("_match") for record in matched],
        [(int(record.get("at", [0, 0])[0]), int(record.get("at", [0, 0])[1]), int(record.get("size", [800, 600])[0]), int(record.get("size", [800, 600])[1])) for record in matched],
    )
    return {"ok": True, "snapshot": name, "restored": restored, "missing": len(saved.get("windows", [])) - restored}


def display_name(monitor: dict[str, Any]) -> str:
    connector = str(monitor.get("name", "Display"))
    model = str(monitor.get("model", "")).strip()
    if connector.startswith(("eDP-", "LVDS-")):
        return "Built-in display"
    if model and not model.lower().startswith("0x") and model.lower() not in ("unknown", "none"):
        return model
    if connector.startswith("HDMI-"):
        return "HDMI display"
    if connector.startswith("DP-"):
        return "DisplayPort display"
    return connector


def panel_revision() -> str:
    try:
        return hashlib.sha256(Path(__file__).with_name("Panel.qml").read_bytes()).hexdigest()[:16]
    except OSError:
        return "unavailable"


def status() -> dict[str, Any]:
    try:
        monitors = hypr_json("monitors")
        clients = hypr_json("clients")
        settings = load_settings()
        native_layouts = {ws["id"]: ws.get("tiledLayout", "unknown") for ws in hypr_json("workspaces")}
        display_statuses = []
        for monitor in monitors:
            workspace_id = monitor.get("activeWorkspace", {}).get("id")
            windows = [item for item in clients if item.get("mapped", True) and not item.get("hidden", False) and item.get("workspace", {}).get("id") == workspace_id]
            floating = sum(bool(item.get("floating")) for item in windows)
            tiled = len(windows) - floating
            native_layout = native_layouts.get(workspace_id, "unknown")
            local = settings_for_workspace(settings, workspace_id)
            recorded = settings["workspaceModes"].get(str(workspace_id), {})
            if not windows:
                mode, label = "empty", "Empty workspace"
            elif tiled == len(windows):
                mode, label = native_layout, native_layout.title() + " tiling"
            elif floating == len(windows):
                mode = recorded.get("mode") if recorded.get("mode") in ("free", "zoned") else "free"
                label = recorded.get("label") if mode == recorded.get("mode") else "Free workspace"
            else:
                mode, label = "mixed", "Mixed tiled + floating"
            display_statuses.append({
                "name": monitor.get("name", ""), "displayName": display_name(monitor),
                "description": monitor.get("description", ""),
                "focused": bool(monitor.get("focused")), "workspaceId": workspace_id,
                "windows": len(windows), "floating": floating, "tiled": tiled,
                "mode": mode, "modeLabel": label, "nativeLayout": native_layout,
                "layout": recorded.get("layout", "") if mode == "zoned" else "",
                "editorZones": local["monitorZones"].get(monitor.get("name", ""), local["editorZones"]),
                "gap": local["gap"], "edgeMargin": local["edgeMargin"],
                "rows": local.get("gridRows", recorded.get("rows", 2)), "columns": local.get("gridColumns", recorded.get("columns", 2)),
            })
        focused = next((item for item in display_statuses if item["focused"]), display_statuses[0] if display_statuses else {})
        return {
            "ok": True, "connected": True, **focused, "monitors": display_statuses,
            "gap": focused.get("gap", settings["gap"]), "edgeMargin": focused.get("edgeMargin", settings["edgeMargin"]),
            "changeScope": settings["changeScope"], "uiRevision": panel_revision(),
            "snapshots": sorted(load_snapshots()), "layouts": list(LAYOUTS),
        }
    except (HyprError, IndexError) as error:
        return {"ok": False, "connected": False, "error": str(error), "windows": 0, "floating": 0, "tiled": 0, "mode": "unavailable", "modeLabel": "Unavailable", "gap": DEFAULT_GAP, "edgeMargin": DEFAULT_EDGE_MARGIN, "monitors": [], "snapshots": []}


def set_scope(value: str) -> dict[str, Any]:
    if value not in ("workspace", "all"):
        raise ValueError("scope must be workspace or all")
    settings = load_base_settings()
    settings["changeScope"] = value
    save_settings(settings)
    return {"ok": True, "changeScope": value, "modeLabel": "Scope saved — no windows moved"}


def scope_targets(monitor_name: str | None, scope: str, workspace_id: int | None = None) -> list[dict[str, Any]]:
    if scope == "workspace":
        monitor = selected_monitor(monitor_name)
        workspace = monitor["activeWorkspace"]
        if workspace_id is not None and workspace.get("id") != workspace_id:
            workspace = next((item for item in hypr_json("workspaces") if item.get("id") == workspace_id and item.get("monitor") == monitor["name"]), None)
            if workspace is None: raise HyprError("Selected workspace moved or disappeared; refresh and try again")
        return [{"monitor": monitor["name"], "workspace": workspace}]
    monitors = {monitor["name"]: monitor for monitor in hypr_json("monitors")}
    targets = {}
    for workspace in hypr_json("workspaces"):
        if workspace.get("id", 0) > 0 and workspace.get("monitor") in monitors:
            targets[workspace["id"]] = {"monitor": workspace["monitor"], "workspace": workspace}
    for name, monitor in monitors.items():
        workspace = monitor.get("activeWorkspace", {})
        if workspace.get("id", 0) > 0:
            targets.setdefault(workspace["id"], {"monitor": name, "workspace": workspace})
    return [targets[key] for key in sorted(targets)]


def apply_scoped(args: argparse.Namespace) -> dict[str, Any]:
    scope = load_base_settings()["changeScope"]
    targets = scope_targets(args.monitor, scope, getattr(args, "workspace", None))
    if not targets:
        raise HyprError("No eligible workspaces on connected displays")
    results = []; errors = []
    for target in targets:
        token = TARGET.set(target)
        try:
            monitor = target["monitor"]
            if args.command == "layout": result = apply_layout(args.name, monitor)
            elif args.command == "grid": result = apply_grid(args.rows, args.columns, args.gap, args.edge_margin, monitor)
            elif args.command == "spacing": result = configure_spacing(args.gap, args.edge_margin)
            elif args.command == "custom": result = apply_custom_zones(args.zones_json, args.gap, args.edge_margin, monitor)
            elif args.command in ("tile", "scrolling"): result = tile_workspace(monitor, "scrolling" if args.command == "scrolling" else "dwindle")
            else: result = float_workspace(monitor)
            results.append(result)
        except (HyprError, ValueError) as error:
            errors.append(f"Workspace {target['workspace']['id']}: {error}")
        finally:
            TARGET.reset(token)
    result = dict(results[0]) if results else {}
    result.update(ok=not errors, changeScope=scope, workspaces=len(results))
    if scope == "all" and results:
        result["modeLabel"] = f"Applied to {len(results)} workspaces"
    if errors: result["error"] = "; ".join(errors)
    return result


def output(value: dict[str, Any]) -> None:
    print(json.dumps(value, separators=(",", ":")))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status")
    scope_parser = sub.add_parser("scope")
    scope_parser.add_argument("value", choices=("workspace", "all"))
    layout_parser = sub.add_parser("layout")
    layout_parser.add_argument("name", choices=LAYOUTS)
    layout_parser.add_argument("monitor", nargs="?")
    grid_parser = sub.add_parser("grid")
    grid_parser.add_argument("rows", type=int)
    grid_parser.add_argument("columns", type=int)
    grid_parser.add_argument("gap", type=int, nargs="?")
    grid_parser.add_argument("edge_margin", type=int, nargs="?")
    grid_parser.add_argument("monitor", nargs="?")
    spacing_parser = sub.add_parser("spacing")
    spacing_parser.add_argument("gap", type=int)
    spacing_parser.add_argument("edge_margin", type=int)
    spacing_parser.add_argument("monitor", nargs="?")
    custom_parser = sub.add_parser("custom")
    custom_parser.add_argument("zones_json")
    custom_parser.add_argument("gap", type=int, nargs="?")
    custom_parser.add_argument("edge_margin", type=int, nargs="?")
    custom_parser.add_argument("monitor", nargs="?")
    tile_parser = sub.add_parser("tile")
    tile_parser.add_argument("monitor", nargs="?")
    scrolling_parser = sub.add_parser("scrolling")
    scrolling_parser.add_argument("monitor", nargs="?")
    scroll_focus_parser = sub.add_parser("scroll-focus")
    scroll_focus_parser.add_argument("direction", choices=("left", "right"))
    scroll_focus_parser.add_argument("monitor", nargs="?")
    float_parser = sub.add_parser("float-all")
    float_parser.add_argument("monitor", nargs="?")
    rotate_parser = sub.add_parser("rotate")
    rotate_parser.add_argument("monitor", nargs="?")
    sub.add_parser("toggle-float")
    sub.add_parser("drag")
    sub.add_parser("stack")
    save_parser = sub.add_parser("save")
    save_parser.add_argument("name", nargs="?", default="default")
    restore_parser = sub.add_parser("restore")
    restore_parser.add_argument("name", nargs="?", default="default")
    for scoped_parser in (layout_parser, grid_parser, spacing_parser, custom_parser, tile_parser, scrolling_parser, scroll_focus_parser, float_parser):
        scoped_parser.add_argument("--workspace", type=int, help="Pin the workspace selected in the UI")
    args = parser.parse_args()
    try:
        if args.command == "status": result = status()
        elif args.command == "scope": result = set_scope(args.value)
        elif args.command in ("layout", "grid", "spacing", "custom", "tile", "scrolling", "float-all"):
            result = apply_scoped(args)
        elif args.command == "rotate": result = rotate_placements(args.monitor)
        elif args.command == "scroll-focus": result = scroll_focus(args.direction, args.monitor, args.workspace)
        elif args.command == "toggle-float": result = float_active()
        elif args.command == "drag": result = drag_window()
        elif args.command == "stack": result = group_active()
        elif args.command == "save": result = save_snapshot(args.name)
        else: result = restore_snapshot(args.name)
        output(result)
        return 0 if result.get("ok") else 1
    except (HyprError, ValueError) as error:
        output({"ok": False, "error": str(error)})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
