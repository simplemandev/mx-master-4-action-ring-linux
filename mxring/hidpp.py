"""Minimal HID++ 2.0 client over Linux hidraw.

HID++ is Logitech's vendor protocol. Every packet looks like:

    [report_id, device_index, feature_index, function|sw_id, params...]

  * report_id    0x10 = short (7 bytes), 0x11 = long (20 bytes). We always send long.
  * device_index 0xFF for a device connected directly (Bluetooth / USB cable).
  * feature_index  devices number their features; feature 0x0000 (ROOT) maps
                   a feature ID such as 0x19B0 (haptics) to its index.
  * function     high nibble = function number, low nibble = our "software id",
                 so we can tell our replies (sw_id != 0) from device events (sw_id == 0).

Protocol details were taken from Solaar (lib/logitech_receiver).
"""

from __future__ import annotations

import os
import select
import struct
from dataclasses import dataclass
from pathlib import Path

LOGITECH_VENDOR = 0x046D
REPORT_SHORT = 0x10
REPORT_LONG = 0x11
LONG_LEN = 20
DEVICE_DIRECT = 0xFF
SW_ID = 0x0A  # Solaar uses 0x0B; ours differs so both can run side by side

# Feature IDs
F_ROOT = 0x0000
F_FEATURE_SET = 0x0001
F_REPROG_CONTROLS_V4 = 0x1B04
F_HAPTIC = 0x19B0


class HidppError(Exception):
    pass


@dataclass
class Packet:
    report_id: int
    device: int
    feature_index: int
    function: int  # high nibble already isolated, e.g. 0x00, 0x10, ...
    sw_id: int
    data: bytes

    @property
    def is_notification(self) -> bool:
        return self.sw_id == 0


def find_hidraw(name_part: str = "MX Master 4") -> str | None:
    """Return /dev/hidrawN of the first Logitech device whose name contains name_part."""
    for node in sorted(Path("/sys/class/hidraw").glob("hidraw*")):
        try:
            uevent = (node / "device" / "uevent").read_text()
        except OSError:
            continue
        props = dict(line.split("=", 1) for line in uevent.splitlines() if "=" in line)
        hid_id = props.get("HID_ID", "")
        if f"{LOGITECH_VENDOR:08X}" in hid_id.upper() and name_part in props.get("HID_NAME", ""):
            return f"/dev/{node.name}"
    return None


class HidppDevice:
    def __init__(self, path: str, device_index: int = DEVICE_DIRECT):
        self.path = path
        self.device_index = device_index
        self.fd = os.open(path, os.O_RDWR)
        self._feature_cache: dict[int, int] = {}
        self.pending: list[Packet] = []  # notifications received while waiting for a reply

    def close(self) -> None:
        os.close(self.fd)

    # --- low level ---------------------------------------------------------

    def read_packet(self, timeout: float | None) -> Packet | None:
        """Read one HID++ packet. Non-HID++ reports (plain mouse movement) are skipped."""
        while True:
            ready, _, _ = select.select([self.fd], [], [], timeout)
            if not ready:
                return None
            raw = os.read(self.fd, 64)
            if len(raw) < 4 or raw[0] not in (REPORT_SHORT, REPORT_LONG):
                continue
            return Packet(raw[0], raw[1], raw[2], raw[3] & 0xF0, raw[3] & 0x0F, bytes(raw[4:]))

    def send(self, feature_index: int, function: int, params: bytes = b"") -> None:
        body = bytes([REPORT_LONG, self.device_index, feature_index, (function & 0xF0) | SW_ID]) + params
        os.write(self.fd, body.ljust(LONG_LEN, b"\x00")[:LONG_LEN])

    def request(self, feature_index: int, function: int, params: bytes = b"", timeout: float = 2.0) -> bytes:
        """Send a request and wait for its reply. Returns the reply params (16 bytes)."""
        self.send(feature_index, function, params)
        while True:
            pkt = self.read_packet(timeout)
            if pkt is None:
                raise HidppError(f"timeout: feature_index=0x{feature_index:02X} fn=0x{function:02X}")
            if pkt.sw_id == SW_ID and pkt.feature_index == 0xFF and pkt.data[:2] == bytes([feature_index, (function & 0xF0) | SW_ID]):
                raise HidppError(f"device error 0x{pkt.data[2]:02X} for feature_index=0x{feature_index:02X} fn=0x{function:02X}")
            if pkt.sw_id == SW_ID and pkt.feature_index == feature_index and pkt.function == (function & 0xF0):
                return pkt.data
            if pkt.is_notification:
                self.pending.append(pkt)

    # --- features ----------------------------------------------------------

    def feature_index(self, feature_id: int) -> int:
        """Map a feature ID (e.g. 0x19B0) to the device's index for it. 0 = unsupported."""
        if feature_id not in self._feature_cache:
            reply = self.request(0x00, 0x00, struct.pack("!H", feature_id))
            self._feature_cache[feature_id] = reply[0]
        return self._feature_cache[feature_id]

    def feature_request(self, feature_id: int, function: int, params: bytes = b"") -> bytes:
        idx = self.feature_index(feature_id)
        if idx == 0 and feature_id != F_ROOT:
            raise HidppError(f"feature 0x{feature_id:04X} not supported by device")
        return self.request(idx, function, params)

    def protocol_version(self) -> tuple[int, int]:
        reply = self.request(0x00, 0x10)
        return reply[0], reply[1]

    def list_features(self) -> list[tuple[int, int, int]]:
        """Return [(index, feature_id, version)]."""
        count = self.feature_request(F_FEATURE_SET, 0x00)[0]
        out = []
        for i in range(1, count + 1):
            r = self.feature_request(F_FEATURE_SET, 0x10, bytes([i]))
            out.append((i, struct.unpack("!H", r[:2])[0], r[3]))
        return out
