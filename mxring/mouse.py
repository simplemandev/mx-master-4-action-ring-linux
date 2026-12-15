"""High-level helpers on top of hidpp.py: haptics and button diversion."""

from __future__ import annotations

import struct
from dataclasses import dataclass

from .hidpp import F_HAPTIC, F_REPROG_CONTROLS_V4, HidppDevice, Packet

# Waveform numbers, from Solaar hidpp20_constants.HapticWaveForms
WAVEFORMS = {
    "SHARP_STATE_CHANGE": 0x00,
    "DAMP_STATE_CHANGE": 0x01,
    "SHARP_COLLISION": 0x02,
    "DAMP_COLLISION": 0x03,
    "SUBTLE_COLLISION": 0x04,
    "HAPPY_ALERT": 0x05,
    "ANGRY_ALERT": 0x06,
    "COMPLETED": 0x07,
    "SQUARE": 0x08,
    "WAVE": 0x09,
    "FIREWORK": 0x0A,
    "MAD": 0x0B,
    "KNOCK": 0x0C,
    "JINGLE": 0x0D,
    "RINGING": 0x0E,
    "WHISPER_COLLISION": 0x1B,
}

# setCidReporting flag bits (value bit + its "valid" bit right above it)
DIVERT = 0x01
DIVERT_VALID = 0x02
RAW_XY = 0x10
RAW_XY_VALID = 0x20

# getCidInfo capability bits (bytes 4 and 8 combined, see Solaar KeyFlag)
CAN_DIVERT = 0x20
CAN_RAW_XY = 0x100


class Haptics:
    def __init__(self, dev: HidppDevice):
        self.dev = dev

    def supported_waveforms(self) -> list[str]:
        mask = int.from_bytes(self.dev.feature_request(F_HAPTIC, 0x00)[4:8])
        return [name for name, num in WAVEFORMS.items() if mask & (1 << num)]

    def level(self) -> int:
        r = self.dev.feature_request(F_HAPTIC, 0x10)
        return r[1] if r[0] & 0x01 else 0

    def set_level(self, percent: int) -> None:
        params = b"\x00\x32" if percent <= 0 else bytes([1, min(percent, 100)])
        self.dev.feature_request(F_HAPTIC, 0x20, params)

    def pulse(self, name: str, wait: bool = True) -> None:
        """Play a waveform by name, e.g. pulse("SUBTLE_COLLISION").
        wait=False sends without waiting for the reply (lowest latency, for use inside the event loop)."""
        params = bytes([WAVEFORMS[name.upper()]])
        if wait:
            self.dev.feature_request(F_HAPTIC, 0x40, params)
        else:
            self.dev.send(self.dev.feature_index(F_HAPTIC), 0x40, params)


@dataclass
class Control:
    cid: int
    task: int
    flags: int
    divert_flags: int = 0

    @property
    def divertable(self) -> bool:
        return bool(self.flags & CAN_DIVERT)

    @property
    def raw_xy_capable(self) -> bool:
        return bool(self.flags & CAN_RAW_XY)


class Controls:
    """Feature 0x1B04: list buttons and divert them to software."""

    def __init__(self, dev: HidppDevice):
        self.dev = dev

    def list(self) -> list[Control]:
        count = self.dev.feature_request(F_REPROG_CONTROLS_V4, 0x00)[0]
        out = []
        for i in range(count):
            r = self.dev.feature_request(F_REPROG_CONTROLS_V4, 0x10, bytes([i]))
            cid, task, flags1, _pos, _group, _gmask, flags2 = struct.unpack("!HHBBBBB", r[:9])
            ctl = Control(cid, task, flags1 | (flags2 << 8))
            rep = self.dev.feature_request(F_REPROG_CONTROLS_V4, 0x20, struct.pack("!H", cid))
            ctl.divert_flags = rep[2]
            out.append(ctl)
        return out

    def divert(self, cid: int, on: bool, raw_xy: bool = False) -> None:
        """Temporarily divert a button: presses come as HID++ events, not normal clicks.
        raw_xy=True also reports mouse movement while the button is held (for gestures)."""
        bits = DIVERT_VALID | (DIVERT if on else 0) | RAW_XY_VALID | (RAW_XY if (on and raw_xy) else 0)
        self.dev.feature_request(F_REPROG_CONTROLS_V4, 0x30, struct.pack("!HBH", cid, bits, 0))

    def parse_event(self, pkt: Packet) -> tuple[str, object] | None:
        """Turn a notification into ("buttons", [cids]) or ("move", (dx, dy)); None if unrelated."""
        if pkt.feature_index != self.dev.feature_index(F_REPROG_CONTROLS_V4):
            return None
        if pkt.function == 0x00:
            cids = [c for c in struct.unpack("!HHHH", pkt.data[:8]) if c]
            return ("buttons", cids)
        if pkt.function == 0x10:
            return ("move", struct.unpack("!hh", pkt.data[:4]))
        return None
