"""Virtual keyboard through /dev/uinput (no third-party modules).

The kernel sees it as a real keyboard, so it works on Wayland (GNOME, KDE, ...) and X11.
Access to /dev/uinput is granted by the udev rule (TAG+="uaccess").
"""

from __future__ import annotations

import fcntl
import os
import struct
import time

from .keys import KEYS

UI_SET_EVBIT = 0x40045564
UI_SET_KEYBIT = 0x40045565
UI_DEV_SETUP = 0x405C5503
UI_DEV_CREATE = 0x5501
UI_DEV_DESTROY = 0x5502
EV_SYN, EV_KEY, SYN_REPORT = 0x00, 0x01, 0x00
BUS_VIRTUAL = 0x06


class UinputKeyboard:
    def __init__(self, path: str = "/dev/uinput", name: str = "MX Ring virtual keyboard"):
        self.fd = os.open(path, os.O_WRONLY | os.O_NONBLOCK)
        fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_KEY)
        for _sym, code in KEYS.values():
            fcntl.ioctl(self.fd, UI_SET_KEYBIT, code)
        # struct uinput_setup { struct input_id {u16 bustype, vendor, product, version}; char name[80]; u32 ff_effects_max; }
        setup = struct.pack("HHHH80sI", BUS_VIRTUAL, 0x1234, 0x5678, 1, name.encode()[:79], 0)
        fcntl.ioctl(self.fd, UI_DEV_SETUP, setup)
        fcntl.ioctl(self.fd, UI_DEV_CREATE)
        time.sleep(0.2)  # let the compositor / X server pick up the new device

    def _emit(self, etype: int, code: int, value: int) -> None:
        now = time.time()
        sec = int(now)
        os.write(self.fd, struct.pack("llHHi", sec, int((now - sec) * 1e6), etype, code, value))

    def press(self, codes: list[int]) -> None:
        """Press codes in order, then release in reverse order."""
        for code in codes:
            self._emit(EV_KEY, code, 1)
            self._emit(EV_SYN, SYN_REPORT, 0)
        time.sleep(0.01)
        for code in reversed(codes):
            self._emit(EV_KEY, code, 0)
            self._emit(EV_SYN, SYN_REPORT, 0)

    def close(self) -> None:
        try:
            fcntl.ioctl(self.fd, UI_DEV_DESTROY)
        finally:
            os.close(self.fd)
