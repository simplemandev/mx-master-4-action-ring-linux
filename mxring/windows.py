"""Which application is in front? Used to pick a per-application ring profile.

X11: _NET_ACTIVE_WINDOW + WM_CLASS (e.g. instance "Navigator", class "firefox").
Wayland: compositors do not expose the active window to other programs (GNOME has no public API),
         so profiles are not available there and the default ring is used.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class WindowInfo:
    instance: str  # first part of WM_CLASS, e.g. "Navigator"
    wm_class: str  # second part, e.g. "firefox"
    title: str

    def names(self) -> list[str]:
        return [n for n in (self.instance, self.wm_class) if n]


class X11ActiveWindow:
    """Own X connection: Xlib is not thread-safe, and this runs in the mouse thread."""

    def __init__(self):
        from Xlib import X, display

        self._X = X
        self.display = display.Display()
        self.root = self.display.screen().root
        self.NET_ACTIVE_WINDOW = self.display.intern_atom("_NET_ACTIVE_WINDOW")
        self.NET_WM_NAME = self.display.intern_atom("_NET_WM_NAME")
        self.UTF8_STRING = self.display.intern_atom("UTF8_STRING")

    def get(self) -> WindowInfo | None:
        try:
            prop = self.root.get_full_property(self.NET_ACTIVE_WINDOW, self._X.AnyPropertyType)
            if not prop or not prop.value or not prop.value[0]:
                return None
            win = self.display.create_resource_object("window", prop.value[0])
            cls = win.get_wm_class() or ("", "")
            name = win.get_full_property(self.NET_WM_NAME, self.UTF8_STRING)
            title = name.value.decode(errors="replace") if name and name.value else ""
            return WindowInfo(cls[0] or "", cls[1] or "", title)
        except Exception as e:  # window closed in between, etc.
            log.debug("active window lookup failed: %s", e)
            return None


class NoActiveWindow:
    def get(self) -> WindowInfo | None:
        return None


def make_active_window(session: str):
    if session == "x11":
        try:
            return X11ActiveWindow()
        except Exception:
            log.exception("cannot query the active window; per-app profiles disabled")
    else:
        log.info("Wayland: the active window is not available, per-app profiles disabled (default ring is used)")
    return NoActiveWindow()
