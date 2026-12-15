"""A fake Logi Bolt receiver speaking HID++ over a socketpair, for tests without hardware."""
import os
import socket
import struct
import threading

NAME_FEATURE_INDEX = 3


class FakeReceiver(threading.Thread):
    """slots: {slot: device name}; slots missing from the dict answer with a HID++ 1.0 error."""

    def __init__(self, slots: dict[int, str]):
        super().__init__(daemon=True)
        self.slots = slots
        self.host, self.peer = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        self.requests: list[bytes] = []

    def opener(self, path, slot):
        from mxring.hidpp import HidppDevice
        return HidppDevice(path, slot, fd=os.dup(self.host.fileno()))

    def run(self):
        while True:
            try:
                req = self.peer.recv(64)
            except OSError:
                return
            if not req:
                return
            self.requests.append(req)
            for reply in self.answer(req):
                self.peer.send(reply)

    def answer(self, req: bytes) -> list[bytes]:
        slot, fidx, fn = req[1], req[2], req[3]
        name = self.slots.get(slot)
        if name is None:  # unknown / empty slot: HID++ 1.0 error, short report
            return [bytes([0x10, slot, 0x8F, fidx, fn, 0x09, 0x00])]
        # a notification from another device on the same receiver must be ignored by the client
        noise = bytes([0x11, 0x7, 0x05, 0x00]).ljust(20, b"\0")
        if fidx == 0x00 and fn & 0xF0 == 0x00:  # ROOT.getFeature
            feature = struct.unpack("!H", req[4:6])[0]
            idx = NAME_FEATURE_INDEX if feature == 0x0005 else 0
            return [noise, bytes([0x11, slot, 0, fn, idx]).ljust(20, b"\0")]
        if fidx == NAME_FEATURE_INDEX and fn & 0xF0 == 0x00:  # getCount
            return [bytes([0x11, slot, fidx, fn, len(name)]).ljust(20, b"\0")]
        if fidx == NAME_FEATURE_INDEX and fn & 0xF0 == 0x10:  # getName(offset)
            chunk = name.encode()[req[4]:req[4] + 16]
            return [bytes([0x11, slot, fidx, fn]) + chunk.ljust(16, b"\0")]
        return [bytes([0x11, slot, 0xFF, fidx, fn, 0x02]).ljust(20, b"\0")]  # HID++ 2.0 error
