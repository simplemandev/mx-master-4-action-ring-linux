"""Detect the desktop session and pick backends that work in it.

              X11                 Wayland
keys          XTest (python-xlib) uinput (/dev/uinput)
ring position under the pointer   screen center (Wayland hides the global pointer position)
overlay       GTK3 on X11         GTK3 via XWayland (GDK_BACKEND=x11)

Every choice can be overridden in config.json -> "platform".
"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class SessionSetup:
    session: str  # "x11" | "wayland"
    keys: str  # "xtest" | "uinput"
    position: str  # "pointer" | "center"
    connection: str  # "auto" | "bluetooth" | "bolt"

    def describe(self) -> str:
        return f"session={self.session} keys={self.keys} ring={self.position} connection={self.connection}"


def detect_session(env=os.environ) -> str:
    if env.get("XDG_SESSION_TYPE") == "wayland" or env.get("WAYLAND_DISPLAY"):
        return "wayland"
    return "x11"


def choose(platform_cfg: dict, env=os.environ) -> SessionSetup:
    session = detect_session(env)
    keys = platform_cfg.get("keys", "auto")
    position = platform_cfg.get("position", "auto")
    if keys == "auto":
        keys = "xtest" if session == "x11" else "uinput"
    if position == "auto":
        position = "pointer" if session == "x11" else "center"
    return SessionSetup(session, keys, position, platform_cfg.get("connection", "auto"))


def prepare_gtk(setup: SessionSetup) -> None:
    """Must run before Gtk is imported: on Wayland draw the overlay through XWayland,
    because native Wayland clients cannot place a popup at an absolute screen position."""
    if setup.session == "wayland":
        os.environ["GDK_BACKEND"] = "x11"
