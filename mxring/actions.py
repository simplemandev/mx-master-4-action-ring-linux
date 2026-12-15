"""Execute ring item actions on X11."""

from __future__ import annotations

import logging
import subprocess

from Xlib import XK, display
from Xlib.ext import xtest

log = logging.getLogger(__name__)

ALIASES = {
    "ctrl": "Control_L", "control": "Control_L", "alt": "Alt_L", "shift": "Shift_L",
    "super": "Super_L", "win": "Super_L", "meta": "Super_L",
    "enter": "Return", "esc": "Escape", "tab": "Tab", "space": "space", "backspace": "BackSpace",
    "delete": "Delete", "del": "Delete", "home": "Home", "end": "End",
    "pageup": "Prior", "pagedown": "Next", "up": "Up", "down": "Down", "left": "Left", "right": "Right",
}


class Executor:
    def __init__(self):
        self.display = display.Display()

    def _keycode(self, name: str) -> int:
        sym_name = ALIASES.get(name.lower(), name)
        for candidate in (sym_name, sym_name.capitalize(), sym_name.upper()):
            sym = XK.string_to_keysym(candidate)
            if sym:
                code = self.display.keysym_to_keycode(sym)
                if code:
                    return code
        raise ValueError(f"unknown key: {name}")

    def press_keys(self, combo: str) -> None:
        """combo like 'ctrl+shift+t': press all in order, release in reverse."""
        codes = [self._keycode(k.strip()) for k in combo.split("+")]
        for code in codes:
            xtest.fake_input(self.display, 2, code)  # 2 = KeyPress
        for code in reversed(codes):
            xtest.fake_input(self.display, 3, code)  # 3 = KeyRelease
        self.display.sync()

    def run(self, action: dict) -> None:
        kind = action.get("type")
        try:
            if kind == "keys":
                self.press_keys(action["keys"])
            elif kind == "command":
                subprocess.Popen(action["command"], shell=True, start_new_session=True,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                log.warning("unknown action type: %s", kind)
        except Exception:
            log.exception("action failed: %s", action)
