"""Execute ring item actions. Key combos go through XTest (X11) or uinput (Wayland/any)."""

from __future__ import annotations

import logging
import subprocess

from .keys import keysym_name, linux_code, parse_combo

log = logging.getLogger(__name__)


class XTestKeys:
    """X11 only: synthesizes key events in the X server."""

    def __init__(self):
        from Xlib import XK, display  # imported lazily: not needed on Wayland
        from Xlib.ext import xtest

        XK.load_keysym_group("xf86")
        self._XK, self._xtest = XK, xtest
        self.display = display.Display()

    def _keycode(self, name: str) -> int:
        sym = self._XK.string_to_keysym(keysym_name(name))
        code = self.display.keysym_to_keycode(sym) if sym else 0
        if not code:
            raise ValueError(f"key '{name}' is not on the current X keyboard map")
        return code

    def press(self, names: list[str]) -> None:
        codes = [self._keycode(n) for n in names]
        for code in codes:
            self._xtest.fake_input(self.display, 2, code)  # 2 = KeyPress
        for code in reversed(codes):
            self._xtest.fake_input(self.display, 3, code)  # 3 = KeyRelease
        self.display.sync()


class UinputKeys:
    """Kernel-level virtual keyboard: works on Wayland and X11."""

    def __init__(self):
        from .uinput import UinputKeyboard

        self.kbd = UinputKeyboard()

    def press(self, names: list[str]) -> None:
        self.kbd.press([linux_code(n) for n in names])


def make_keys(backend: str):
    try:
        return UinputKeys() if backend == "uinput" else XTestKeys()
    except PermissionError:
        log.error("no access to /dev/uinput: run ./install.sh (udev rule) and re-login; key actions disabled")
    except Exception:
        log.exception("key backend '%s' failed; key actions disabled", backend)
    return None


class Executor:
    def __init__(self, keys_backend: str):
        self.keys = make_keys(keys_backend)

    def run(self, action: dict) -> None:
        kind = action.get("type")
        try:
            if kind == "keys":
                if self.keys is None:
                    log.error("key action skipped: no working key backend")
                    return
                self.keys.press(parse_combo(action["keys"]))
            elif kind == "command":
                subprocess.Popen(action["command"], shell=True, start_new_session=True,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                log.warning("unknown action type: %s", kind)
        except Exception:
            log.exception("action failed: %s", action)
