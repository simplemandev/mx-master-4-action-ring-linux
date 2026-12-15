"""Configuration: ~/.config/mxring/config.json (created with defaults on first run).

Item action types:
  {"type": "keys",    "keys": "ctrl+c"}          - press a key combination (names: mxring/keys.py)
  {"type": "command", "command": "gnome-calculator"}  - run a shell command
"platform" (all "auto" by default, picked at daemon start):
  keys:       "auto" | "xtest" (X11) | "uinput" (Wayland or X11)
  position:   "auto" | "pointer" (ring under the cursor, X11) | "center" (screen center)
  connection: "auto" (Bluetooth, then Bolt) | "bluetooth" | "bolt"
Haptic values are waveform names from mouse.WAVEFORMS, or null for none.
Items go clockwise starting from the top.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

CONFIG_PATH = Path.home() / ".config" / "mxring" / "config.json"

DEFAULT_CONFIG = {
    "haptics": {
        "open": "WHISPER_COLLISION",
        "hover": "SUBTLE_COLLISION",
        "confirm": "DAMP_STATE_CHANGE",
        "cancel": None,
    },
    "gesture": {"dead_zone": 60, "radius": 150},
    "platform": {"keys": "auto", "position": "auto", "connection": "auto"},
}

_COMMON = {
    "copy": {"label": "Копировать", "icon": "edit-copy", "action": {"type": "keys", "keys": "ctrl+c"}},
    "paste": {"label": "Вставить", "icon": "edit-paste", "action": {"type": "keys", "keys": "ctrl+v"}},
    "next_tab": {"label": "След. вкладка", "icon": "go-next", "action": {"type": "keys", "keys": "ctrl+tab"}},
    "desktop": {"label": "Рабочий стол", "icon": "user-desktop", "action": {"type": "keys", "keys": "super+d"}},
    "terminal": {"label": "Терминал", "icon": "utilities-terminal", "action": {"type": "keys", "keys": "ctrl+alt+t"}},
    "undo": {"label": "Отменить", "icon": "edit-undo", "action": {"type": "keys", "keys": "ctrl+z"}},
}


def default_items(desktop: str) -> list[dict]:
    """Default ring for the current desktop (XDG_CURRENT_DESKTOP), clockwise from the top."""
    c = _COMMON
    if "cinnamon" in desktop.lower():
        screenshot = {"label": "Скриншот", "icon": "applets-screenshooter",
                      "action": {"type": "command", "command": "gnome-screenshot -i"}}
        overview = {"label": "Все окна", "icon": "view-grid-symbolic", "action": {"type": "keys", "keys": "ctrl+alt+up"}}
    else:  # GNOME (Ubuntu), KDE and others: Print opens the screenshot tool, Super opens the overview
        screenshot = {"label": "Скриншот", "icon": "applets-screenshooter", "action": {"type": "keys", "keys": "print"}}
        overview = {"label": "Все окна", "icon": "view-grid-symbolic", "action": {"type": "keys", "keys": "super"}}
    return [c["copy"], c["paste"], c["next_tab"], screenshot, c["desktop"], c["terminal"], c["undo"], overview]


def load_config(path: Path = CONFIG_PATH) -> dict:
    if not path.exists():
        cfg = {**DEFAULT_CONFIG, "items": default_items(os.environ.get("XDG_CURRENT_DESKTOP", ""))}
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2))
        return cfg
    cfg = json.loads(path.read_text())
    # fill in sections missing from an older/partial config
    for key, value in DEFAULT_CONFIG.items():
        if isinstance(value, dict):
            cfg[key] = {**value, **cfg.get(key, {})}
    cfg.setdefault("items", default_items(os.environ.get("XDG_CURRENT_DESKTOP", "")))
    return cfg
