#!/usr/bin/env python3
"""Install or remove Paneweave's marked Hyprland configuration block."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

START = "-- >>> Paneweave managed configuration >>>"
END = "-- <<< Paneweave managed configuration <<<"
BLOCK = f'''{START}
-- Removed cleanly by Paneweave's uninstall script.
hl.config({{
  general = {{
    snap = {{
      enabled = true,
      window_gap = 12,
      monitor_gap = 12,
      respect_gaps = true,
    }},
  }},
}})
o.bind("SHIFT + mouse:272", "Paneweave free-place window", "$HOME/.config/omarchy/plugins/paneweave/paneweave.py drag")
{END}'''


def update(path: Path, install: bool) -> None:
    original = path.read_text(encoding="utf-8") if path.exists() else ""
    pattern = re.compile(rf"\n?{re.escape(START)}.*?{re.escape(END)}\n?", re.DOTALL)
    cleaned = pattern.sub("\n", original).rstrip()
    result = cleaned + ("\n\n" + BLOCK if install else "") + "\n"
    if result != original:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(result, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("install", "remove"))
    args = parser.parse_args()
    update(Path.home() / ".config/hypr/bindings.lua", args.action == "install")


if __name__ == "__main__":
    main()
