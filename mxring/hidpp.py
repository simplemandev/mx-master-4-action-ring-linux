"""Minimal HID++ 2.0 client over Linux hidraw.

HID++ is Logitech's vendor protocol. Every packet looks like:

    [report_id, device_index, feature_index, function|sw_id, params...]

  * report_id    0x10 = short (7 bytes), 0x11 = long (20 bytes). We always send long.
  * device_index 0xFF for a device connected directly (Bluetooth),
                 1..6 for a device paired to a receiver (Bolt), 0xFF = the receiver itself.
  * feature_index  devices number their features; feature 0x0000 (ROOT) maps
                   a feature ID such as 0x19B0 (haptics) to its index.
  * function     high nibble = function number, low nibble = our "software id",
                 so we can tell our replies (sw_id != 0) from device events (sw_id == 0).

Errors: HID++ 2.0 replies [.., 0xFF, feature_index, function|sw_id, code],
        HID++ 1.0 (receivers) reply [.., 0x8F, feature_index, function|sw_id, code].

Protocol details were learned from the Solaar source code (lib/logitech_receiver).
"""

from __future__ import annotations

import os
import select
import struct
from dataclasses import dataclass

REPORT_SHORT = 0x10
REPORT_LONG = 0x11
LONG_LEN = 20
DEVICE_DIRECT = 0xFF
SW_ID = 0x0A  # Solaar uses 0x0B; ours differs so both can run side by side
ERROR_20 = 0xFF
ERROR_10 = 0x8F
RECEIVER_CONNECTION = 0x41  # Bolt/Unifying: [0x10, slot, 0x41, flags, ...] when a paired device (re)connects

# Feature IDs
F_ROOT = 0x0000
F_FEATURE_SET = 0x0001
F_DEVICE_NAME = 0x0005
F_REPROG_CONTROLS_V4 = 0x1B04
F_HAPTIC = 0x19B0
F_WIRELESS_STATUS = 0x1D4B


class HidppError(Exception):
    pass


@dataclass
class Packet:
    raw: bytes

    @property
    def device(self) -> int:
        return self.raw[1]

    @property
    def feature_index(self) -> int:
        return self.raw[2]

    @property
    def function(self) -> int:  # high nibble, e.g. 0x00, 0x10, ...
        return self.raw[3] & 0xF0

    @property
    def sw_id(self) -> int:
        return self.raw[3] & 0x0F

    @property
    def data(self) -> bytes:
        return self.raw[4:]

    @property
    def is_notification(self) -> bool:
        return self.sw_id == 0 and self.feature_index not in (ERROR_10, ERROR_20)


class HidppDevice:
    """One HID++ device reachable through a hidraw node (directly or via a receiver slot)."""

    def __init__(self, path: str, device_index: int = DEVICE_DIRECT, fd: int | None = None):
        self.path = path
        self.device_index = device_index
        self.fd = os.open(path, os.O_RDWR) if fd is None else fd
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
            if len(raw) >= 4 and raw[0] in (REPORT_SHORT, REPORT_LONG):
                return Packet(bytes(raw))

    def next_event(self, timeout: float | None) -> Packet | None:
        """Next notification addressed to this device (others on the same receiver are dropped)."""
        if self.pending:
            return self.pending.pop(0)
        pkt = self.read_packet(timeout)
        if pkt and pkt.device == self.device_index and (pkt.is_notification or pkt.feature_index == RECEIVER_CONNECTION):
            return pkt
        return None

    def send(self, feature_index: int, function: int, params: bytes = b"") -> None:
        body = bytes([REPORT_LONG, self.device_index, feature_index, (function & 0xF0) | SW_ID]) + params
        os.write(self.fd, body.ljust(LONG_LEN, b"\x00")[:LONG_LEN])

    def request(self, feature_index: int, function: int, params: bytes = b"", timeout: float = 2.0) -> bytes:
        """Send a request and wait for its reply. Returns the reply params (16 bytes)."""
        fn = (function & 0xF0) | SW_ID
        self.send(feature_index, function, params)
        while True:
            pkt = self.read_packet(timeout)
            if pkt is None:
                raise HidppError(f"timeout: device={self.device_index} feature_index=0x{feature_index:02X} fn=0x{function:02X}")
            if pkt.device != self.device_index:
                continue
            raw = pkt.raw
            if raw[2] in (ERROR_10, ERROR_20) and raw[3] == feature_index and raw[4] == fn:
                raise HidppError(f"device error 0x{raw[5]:02X}: device={self.device_index} "
                                 f"feature_index=0x{feature_index:02X} fn=0x{function:02X}")
            if raw[2] == feature_index and raw[3] == fn:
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

    def name(self) -> str:
        length = self.feature_request(F_DEVICE_NAME, 0x00)[0]
        out = b""
        while len(out) < length:
            out += self.feature_request(F_DEVICE_NAME, 0x10, bytes([len(out)]))
        return out[:length].decode(errors="replace")

    def list_features(self) -> list[tuple[int, int, int]]:
        """Return [(index, feature_id, version)]."""
        count = self.feature_request(F_FEATURE_SET, 0x00)[0]
        out = []
        for i in range(1, count + 1):
            r = self.feature_request(F_FEATURE_SET, 0x10, bytes([i]))
            out.append((i, struct.unpack("!H", r[:2])[0], r[3]))
        return out
