"""Configuration: ~/.config/mxring/config.json (created with defaults on first run).

Item action types:
  {"type": "keys",    "keys": "ctrl+c"}          - press a key combination (X11 XTest)
  {"type": "command", "command": "gnome-calculator"}  - run a shell command
Haptic values are waveform names from mouse.WAVEFORMS, or null for none.
Items go clockwise starting from the top.
"""

from __future__ import annotations

import json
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
    "items": [
        {"label": "Копировать", "icon": "edit-copy", "action": {"type": "keys", "keys": "ctrl+c"}},
        {"label": "Вставить", "icon": "edit-paste", "action": {"type": "keys", "keys": "ctrl+v"}},
        {"label": "След. вкладка", "icon": "go-next", "action": {"type": "keys", "keys": "ctrl+Tab"}},
        {"label": "Скриншот", "icon": "applets-screenshooter", "action": {"type": "command", "command": "gnome-screenshot -i"}},
        {"label": "Рабочий стол", "icon": "user-desktop", "action": {"type": "keys", "keys": "super+d"}},
        {"label": "Терминал", "icon": "utilities-terminal", "action": {"type": "command", "command": "x-terminal-emulator"}},
        {"label": "Отменить", "icon": "edit-undo", "action": {"type": "keys", "keys": "ctrl+z"}},
        {"label": "Все окна", "icon": "view-grid-symbolic", "action": {"type": "keys", "keys": "ctrl+alt+Up"}},
    ],
}


def load_config(path: Path = CONFIG_PATH) -> dict:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(DEFAULT_CONFIG, ensure_ascii=False, indent=2))
        return DEFAULT_CONFIG
    cfg = json.loads(path.read_text())
    # fill in sections missing from an older/partial config
    for key, value in DEFAULT_CONFIG.items():
        if isinstance(value, dict):
            cfg[key] = {**value, **cfg.get(key, {})}
        else:
            cfg.setdefault(key, value)
    return cfg
