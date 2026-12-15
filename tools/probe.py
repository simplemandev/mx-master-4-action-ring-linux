#!/usr/bin/env python3
"""Reconnaissance tool for MX Master 4 over HID++.

  python3 -m tools.probe info              # protocol, features, buttons, haptics
  python3 -m tools.probe pulse WAVE        # play one waveform
  python3 -m tools.probe pulse-all         # play every supported waveform
  python3 -m tools.probe listen [CID ...]  # divert buttons and print their events (Ctrl+C to stop)
"""
import sys
import time

from mxring.hidpp import HidppDevice, find_hidraw
from mxring.mouse import Controls, Haptics

KNOWN_FEATURES = {0x0000: "ROOT", 0x0001: "FEATURE_SET", 0x0003: "DEVICE_FW_VERSION", 0x0005: "DEVICE_NAME",
                  0x1000: "BATTERY_STATUS", 0x1004: "UNIFIED_BATTERY", 0x1B04: "REPROG_CONTROLS_V4",
                  0x19B0: "HAPTIC", 0x2111: "SMART_SHIFT_V2", 0x2121: "HIRES_WHEEL", 0x2150: "THUMB_WHEEL",
                  0x2201: "ADJUSTABLE_DPI", 0x6501: "GESTURE_2", 0x1814: "CHANGE_HOST", 0x1815: "HOSTS_INFO"}


def open_mouse() -> HidppDevice:
    path = find_hidraw()
    if not path:
        sys.exit("MX Master 4 hidraw device not found (is it connected?)")
    try:
        return HidppDevice(path)
    except PermissionError:
        sys.exit(f"No access to {path}. Install the udev rule (see README).")


def info(dev: HidppDevice) -> None:
    print("device:", dev.path, "HID++ protocol", "%d.%d" % dev.protocol_version())
    print("\nfeatures:")
    for idx, fid, ver in dev.list_features():
        print(f"  [{idx:2d}] 0x{fid:04X} v{ver} {KNOWN_FEATURES.get(fid, '')}")
    print("\ncontrols (0x1B04):")
    for c in Controls(dev).list():
        print(f"  cid=0x{c.cid:04X} task=0x{c.task:04X} flags=0x{c.flags:04X} divertable={c.divertable} "
              f"rawXY={c.raw_xy_capable} reporting=0x{c.divert_flags:02X}")
    h = Haptics(dev)
    print("\nhaptic level:", h.level())
    print("waveforms:", ", ".join(h.supported_waveforms()))


def listen(dev: HidppDevice, cids: list[int]) -> None:
    ctl = Controls(dev)
    if not cids:
        cids = [c.cid for c in ctl.list() if c.divertable]
    for cid in cids:
        ctl.divert(cid, True, raw_xy=True)
    print("diverted:", ", ".join(f"0x{c:04X}" for c in cids), "- press buttons, Ctrl+C to stop")
    try:
        while True:
            pkt = dev.pending.pop(0) if dev.pending else dev.read_packet(None)
            ev = ctl.parse_event(pkt)
            stamp = time.strftime("%H:%M:%S")
            if ev:
                kind, val = ev
                print(stamp, kind, [f"0x{c:04X}" for c in val] if kind == "buttons" else val)
            else:
                print(stamp, f"other: fidx=0x{pkt.feature_index:02X} fn=0x{pkt.function:02X} data={pkt.data.hex()}")
    except KeyboardInterrupt:
        pass
    finally:
        for cid in cids:
            ctl.divert(cid, False)
        print("\nrestored")


def main() -> None:
    args = sys.argv[1:] or ["info"]
    dev = open_mouse()
    try:
        if args[0] == "info":
            info(dev)
        elif args[0] == "pulse":
            Haptics(dev).pulse(args[1])
        elif args[0] == "pulse-all":
            h = Haptics(dev)
            for name in h.supported_waveforms():
                print(name)
                h.pulse(name)
                time.sleep(1.2)
        elif args[0] == "listen":
            listen(dev, [int(a, 16) for a in args[1:]])
        else:
            print(__doc__)
    finally:
        dev.close()


if __name__ == "__main__":
    main()
