"""Find the MX Master 4: directly over Bluetooth, or through a Logi Bolt receiver.

Bluetooth: the mouse has its own hidraw node (bus 0005), device index 0xFF.
Bolt:      the receiver (USB 046D:C548) has a hidraw node speaking HID++; the mouse sits
           in one of its slots 1..6. We ask each slot for its name to find the mouse.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from .hidpp import DEVICE_DIRECT, HidppDevice, HidppError

log = logging.getLogger(__name__)

LOGITECH = "046D"
BUS_USB = "0003"
BUS_BLUETOOTH = "0005"
BOLT_RECEIVER_PIDS = {"C548"}
MOUSE_NAME = "MX Master 4"
SYSFS_HIDRAW = Path("/sys/class/hidraw")


@dataclass
class HidrawNode:
    path: str  # /dev/hidrawN
    bus: str  # "0003" usb, "0005" bluetooth
    vendor: str
    product: str
    name: str
    report_descriptor: bytes

    @property
    def speaks_hidpp(self) -> bool:
        # HID++ interface: vendor usage page 0xFF00 + usage 1 (06 00 FF 09 01) and short report id 0x10 (85 10).
        # Checking only "06 00 FF" is not enough: Bolt's touchpad interface contains it too.
        d = self.report_descriptor
        return b"\x06\x00\xff\x09\x01" in d and b"\x85\x10" in d


def list_hidraw(root: Path = SYSFS_HIDRAW) -> list[HidrawNode]:
    nodes = []
    for node in sorted(root.glob("hidraw*")):
        try:
            uevent = (node / "device" / "uevent").read_text()
            desc = (node / "device" / "report_descriptor").read_bytes()
        except OSError:
            continue
        props = dict(line.split("=", 1) for line in uevent.splitlines() if "=" in line)
        parts = props.get("HID_ID", "0:0:0").upper().split(":")
        if len(parts) != 3:
            continue
        bus, vendor, product = (p[-4:] for p in parts)
        nodes.append(HidrawNode(f"/dev/{node.name}", bus, vendor, product, props.get("HID_NAME", ""), desc))
    return nodes


def find_bluetooth(nodes: list[HidrawNode]) -> str | None:
    for n in nodes:
        if n.bus == BUS_BLUETOOTH and n.vendor == LOGITECH and MOUSE_NAME in n.name:
            return n.path
    return None


def find_bolt_receivers(nodes: list[HidrawNode]) -> list[str]:
    return [n.path for n in nodes
            if n.bus == BUS_USB and n.vendor == LOGITECH and n.product in BOLT_RECEIVER_PIDS and n.speaks_hidpp]


def find_slot(receiver_path: str, opener=HidppDevice) -> HidppDevice | None:
    """Open the receiver and return a HidppDevice bound to the slot holding the mouse (if online)."""
    for slot in range(1, 7):
        dev = opener(receiver_path, slot)
        try:
            name = dev.name()
            log.debug("bolt slot %d: %s", slot, name)
            if MOUSE_NAME in name:
                return dev
        except (HidppError, OSError) as e:  # empty slot or device asleep
            log.debug("bolt slot %d: %s", slot, e)
        dev.close()
    return None


@dataclass
class Connection:
    device: HidppDevice
    kind: str  # "bluetooth" | "bolt"

    def describe(self) -> str:
        if self.kind == "bolt":
            return f"Bolt receiver {self.device.path}, slot {self.device.device_index}"
        return f"Bluetooth {self.device.path}"


def connect(prefer: str = "auto") -> Connection | None:
    """Find and open the mouse. prefer: "auto" (Bluetooth first, then Bolt), "bluetooth" or "bolt"."""
    nodes = list_hidraw()
    order = {"bluetooth": ["bluetooth"], "bolt": ["bolt"]}.get(prefer, ["bluetooth", "bolt"])
    for kind in order:
        if kind == "bluetooth":
            path = find_bluetooth(nodes)
            if path:
                return Connection(HidppDevice(path, DEVICE_DIRECT), "bluetooth")
        else:
            for receiver in find_bolt_receivers(nodes):
                dev = find_slot(receiver)
                if dev:
                    return Connection(dev, "bolt")
    return None
