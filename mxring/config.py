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

"profiles": per-application rings (X11 only), checked in order, first match wins:
  {"name": "Browser", "apps": ["firefox", "google-chrome"], "items": [...],
   "haptics": {...optional overrides...}, "gesture": {...optional overrides...}}
  "apps" are matched against the window's WM_CLASS (instance or class), case-insensitive,
  shell wildcards allowed ("jetbrains-*"). Find a window's class: python3 -m tools.probe window
No profile matches -> top-level "items".
"""

from __future__ import annotations

import fnmatch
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


def _keys(label: str, icon: str, keys: str) -> dict:
    return {"label": label, "icon": icon, "action": {"type": "keys", "keys": keys}}


def default_profiles() -> list[dict]:
    """Example profiles. Copy/paste stay at the top / top-right where it makes sense (muscle memory)."""
    return [
        {"name": "Браузер", "apps": ["firefox", "google-chrome", "chromium*", "brave-browser"], "items": [
            _keys("Новая вкладка", "tab-new", "ctrl+t"),
            _keys("След. вкладка", "go-next", "ctrl+tab"),
            _keys("Вперёд", "go-next", "alt+right"),
            _keys("Обновить", "view-refresh", "f5"),
            _keys("Закрыть вкладку", "window-close", "ctrl+w"),
            _keys("Вернуть вкладку", "edit-undo", "ctrl+shift+t"),
            _keys("Назад", "go-previous", "alt+left"),
            _keys("Пред. вкладка", "go-previous", "ctrl+shift+tab"),
        ]},
        # IntelliJ IDEA / Android Studio, default Linux keymap.
        # Back/Forward (ctrl+alt+left/right) are taken by Cinnamon workspaces, so not used here.
        {"name": "IDE", "apps": ["jetbrains-*"], "items": [
            _keys("Найти действие", "system-search", "ctrl+shift+a"),
            _keys("Запуск", "media-playback-start", "shift+f10"),
            _keys("Структура", "view-list-tree", "ctrl+f12"),
            _keys("Отладка", "debug-run", "shift+f9"),
            _keys("Форматировать", "format-justify-left", "ctrl+alt+l"),
            _keys("Переименовать", "edit-rename", "shift+f6"),
            _keys("Недавние файлы", "document-open-recent", "ctrl+e"),
            _keys("К объявлению", "go-jump", "ctrl+b"),
        ]},
        {"name": "Терминал", "apps": ["gnome-terminal*", "x-terminal-emulator", "tilix", "xfce4-terminal"], "items": [
            _keys("Копировать", "edit-copy", "ctrl+shift+c"),
            _keys("Вставить", "edit-paste", "ctrl+shift+insert"),  # ctrl+shift+v is often taken by clipboard managers (Diodon)
            _keys("След. вкладка", "go-next", "ctrl+pagedown"),
            _keys("Новая вкладка", "tab-new", "ctrl+shift+t"),
            _keys("Прервать", "process-stop", "ctrl+c"),
            _keys("Закрыть вкладку", "window-close", "ctrl+shift+w"),
            _keys("Пред. вкладка", "go-previous", "ctrl+pageup"),
            _keys("Очистить", "edit-clear", "ctrl+l"),
        ]},
        {"name": "Медиа", "apps": ["spotify", "vlc"], "items": [
            _keys("Пауза", "media-playback-pause", "playpause"),
            _keys("Следующий", "media-skip-forward", "nexttrack"),
            _keys("Без звука", "audio-volume-muted", "mute"),
            _keys("Предыдущий", "media-skip-backward", "prevtrack"),
        ]},
    ]


def select_profile(cfg: dict, window) -> dict:
    """Return the ring to show: {"name", "items", "haptics", "gesture"} for the given WindowInfo (or None)."""
    chosen = None
    if window is not None:
        names = [n.lower() for n in window.names()]
        for prof in cfg.get("profiles", []):
            patterns = [p.lower() for p in prof.get("apps", [])]
            if any(fnmatch.fnmatchcase(n, p) for n in names for p in patterns):
                chosen = prof
                break
    if chosen is None or not chosen.get("items"):
        return {"name": "default", "items": cfg["items"], "haptics": cfg["haptics"], "gesture": cfg["gesture"]}
    return {
        "name": chosen.get("name", "?"),
        "items": chosen["items"],
        "haptics": {**cfg["haptics"], **chosen.get("haptics", {})},
        "gesture": {**cfg["gesture"], **chosen.get("gesture", {})},
    }


def load_config(path: Path = CONFIG_PATH) -> dict:
    if not path.exists():
        cfg = {**DEFAULT_CONFIG, "items": default_items(os.environ.get("XDG_CURRENT_DESKTOP", "")),
               "profiles": default_profiles()}
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2))
        return cfg
    cfg = json.loads(path.read_text())
    # fill in sections missing from an older/partial config
    for key, value in DEFAULT_CONFIG.items():
        if isinstance(value, dict):
            cfg[key] = {**value, **cfg.get(key, {})}
    cfg.setdefault("items", default_items(os.environ.get("XDG_CURRENT_DESKTOP", "")))
    cfg.setdefault("profiles", [])
    return cfg
