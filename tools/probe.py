#!/usr/bin/env python3
"""Diagnostics for MX Master 4 over HID++ (Bluetooth or Bolt).

  python3 -m tools.probe info              # connection, features, buttons, haptics
  python3 -m tools.probe pulse WAVE        # play one waveform
  python3 -m tools.probe pulse-all         # play every supported waveform
  python3 -m tools.probe listen [CID ...]  # divert buttons and print their events (Ctrl+C to stop)
  python3 -m tools.probe window            # show the class of the window you click into within 5 s (for profiles)
"""
import sys
import time

from mxring.connection import connect
from mxring.mouse import Controls, Haptics

KNOWN_FEATURES = {0x0000: "ROOT", 0x0001: "FEATURE_SET", 0x0003: "DEVICE_FW_VERSION", 0x0005: "DEVICE_NAME",
                  0x1000: "BATTERY_STATUS", 0x1004: "UNIFIED_BATTERY", 0x1B04: "REPROG_CONTROLS_V4",
                  0x19B0: "HAPTIC", 0x1D4B: "WIRELESS_DEVICE_STATUS", 0x2111: "SMART_SHIFT_V2",
                  0x2121: "HIRES_WHEEL", 0x2150: "THUMB_WHEEL", 0x2201: "ADJUSTABLE_DPI", 0x6501: "GESTURE_2",
                  0x1814: "CHANGE_HOST", 0x1815: "HOSTS_INFO"}


def open_mouse():
    try:
        conn = connect()
    except PermissionError as e:
        sys.exit(f"No access: {e}. Install the udev rule (./install.sh) and reconnect the mouse.")
    if not conn:
        sys.exit("MX Master 4 not found over Bluetooth or Bolt (is it connected and awake?)")
    print("connection:", conn.describe())
    return conn.device


def info(dev) -> None:
    print("name:", dev.name(), "| HID++ protocol", "%d.%d" % dev.protocol_version())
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


def listen(dev, cids: list[int]) -> None:
    ctl = Controls(dev)
    if not cids:
        cids = [c.cid for c in ctl.list() if c.divertable]
    for cid in cids:
        ctl.divert(cid, True, raw_xy=True)
    print("diverted:", ", ".join(f"0x{c:04X}" for c in cids), "- press buttons, Ctrl+C to stop")
    try:
        while True:
            pkt = dev.next_event(None)
            if pkt is None:
                continue
            ev = ctl.parse_event(pkt)
            stamp = time.strftime("%H:%M:%S")
            if ev:
                kind, val = ev
                print(stamp, kind, [f"0x{c:04X}" for c in val] if kind == "buttons" else val)
            else:
                print(stamp, f"other: {pkt.raw.hex()}")
    except KeyboardInterrupt:
        pass
    finally:
        for cid in cids:
            ctl.divert(cid, False)
        print("\nrestored")


def window() -> None:
    from mxring.config import load_config, select_profile
    from mxring.windows import X11ActiveWindow

    print("Switch to the window you want a profile for... (5 s)")
    time.sleep(5)
    w = X11ActiveWindow().get()
    if not w:
        sys.exit("no active window (X11 only)")
    print(f"instance={w.instance!r} class={w.wm_class!r} title={w.title!r}")
    print("current profile:", select_profile(load_config(), w)["name"])
    print(f'use in config: "apps": ["{w.wm_class.lower() or w.instance.lower()}"]')


def main() -> None:
    args = sys.argv[1:] or ["info"]
    if args[0] == "window":
        return window()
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
