"""MX Ring daemon: `python3 -m mxring`.

Threads:
  * GTK main thread  - draws the overlay and runs actions.
  * mouse thread     - reads HID++ events from hidraw, runs RingSelector, sends haptics,
                       and hands UI updates to GTK via GLib.idle_add.
"""

from __future__ import annotations

import fcntl
import logging
import os
import signal
import struct
import sys
import threading
import time

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

from .actions import Executor
from .config import CONFIG_PATH, load_config
from .hidpp import F_REPROG_CONTROLS_V4, HidppDevice, HidppError, find_hidraw
from .mouse import Controls, Haptics
from .overlay import RingOverlay
from .ring import RingSelector

ACTION_RING_CID = 0x01A0
F_WIRELESS_STATUS = 0x1D4B

log = logging.getLogger("mxring")


class MouseThread(threading.Thread):
    def __init__(self, app: "App"):
        super().__init__(daemon=True, name="mouse")
        self.app = app
        self.dev: HidppDevice | None = None
        self.stop = threading.Event()

    def run(self) -> None:
        while not self.stop.is_set():
            path = find_hidraw()
            if not path:
                time.sleep(2)
                continue
            try:
                self.dev = HidppDevice(path)
                self._session(self.dev)
            except (OSError, HidppError) as e:
                log.info("mouse disconnected or not ready: %s", e)
                GLib.idle_add(self.app.on_cancel)
            finally:
                if self.dev:
                    try:
                        self.dev.close()
                    except OSError:
                        pass
                    self.dev = None
            time.sleep(1)

    def _divert(self, controls: Controls) -> None:
        controls.divert(ACTION_RING_CID, True, raw_xy=True)
        log.info("Action Ring button diverted")

    def _session(self, dev: HidppDevice) -> None:
        controls = Controls(dev)
        haptics = Haptics(dev)
        status_idx = dev.feature_index(F_WIRELESS_STATUS)
        haptics.supported_waveforms()  # warms up the feature index cache
        self._divert(controls)
        log.info("connected: %s", dev.path)

        cfg = self.app.cfg
        sel = RingSelector(len(cfg["items"]), **cfg["gesture"])
        held = False

        def pulse(kind: str) -> None:
            name = cfg["haptics"].get(kind)
            if name:
                haptics.pulse(name, wait=False)

        while not self.stop.is_set():
            pkt = dev.pending.pop(0) if dev.pending else dev.read_packet(0.5)
            if pkt is None or not pkt.is_notification:
                continue
            if status_idx and pkt.feature_index == status_idx:  # mouse woke up / reconnected
                log.info("device status changed, re-diverting")
                self._divert(controls)
                continue
            ev = controls.parse_event(pkt)
            if not ev:
                continue
            kind, value = ev
            if kind == "buttons":
                pressed = ACTION_RING_CID in value
                if pressed and not held:
                    held = True
                    cfg = self.app.reload_if_changed()
                    sel = RingSelector(len(cfg["items"]), **cfg["gesture"])
                    pulse("open")
                    GLib.idle_add(self.app.on_open, cfg["items"])
                elif not pressed and held:
                    held = False
                    if sel.selected is not None:
                        pulse("confirm")
                        GLib.idle_add(self.app.on_confirm, cfg["items"][sel.selected])
                    else:
                        pulse("cancel")
                        GLib.idle_add(self.app.on_cancel)
            elif kind == "move" and held:
                if sel.feed(*value) and sel.selected is not None:
                    pulse("hover")
                GLib.idle_add(self.app.on_move, sel.selected, sel.x, sel.y, sel.radius)

    def restore(self) -> None:
        """Give the button back to the system on exit."""
        dev = self.dev
        if dev:
            try:  # fire-and-forget: the mouse thread owns reading, so don't wait for a reply here
                dev.send(dev.feature_index(F_REPROG_CONTROLS_V4), 0x30, struct.pack("!HBH", ACTION_RING_CID, 0x22, 0))
            except (OSError, HidppError):
                pass


class App:
    def __init__(self):
        self.cfg = load_config()
        self._mtime = CONFIG_PATH.stat().st_mtime
        self.overlay = RingOverlay(self.cfg["items"])
        self.executor = Executor()
        self.mouse = MouseThread(self)

    def reload_if_changed(self) -> dict:
        """Re-read the config if the file changed since last time. Keeps the old one if the new is broken."""
        try:
            mtime = CONFIG_PATH.stat().st_mtime
            if mtime != self._mtime:
                self._mtime = mtime
                self.cfg = load_config()
                log.info("config reloaded: %d items", len(self.cfg["items"]))
        except Exception as e:
            log.error("config not reloaded, fix %s: %s", CONFIG_PATH, e)
        return self.cfg

    def on_open(self, items: list[dict]) -> bool:
        self.overlay.items = items
        self.overlay.show_at_pointer()
        return False

    def on_move(self, selected, x, y, radius) -> bool:
        self.overlay.update(selected, x, y, radius)
        return False

    def on_confirm(self, item: dict) -> bool:
        self.overlay.hide()
        log.info("action: %s", item["label"])
        # small delay so the overlay is gone before keys are sent
        GLib.timeout_add(30, lambda: self.executor.run(item["action"]) and False)
        return False

    def on_cancel(self) -> bool:
        self.overlay.hide()
        return False

    def quit(self, *_args) -> None:
        self.mouse.stop.set()
        self.mouse.restore()
        Gtk.main_quit()

    def run(self) -> None:
        log.info("config: %s", CONFIG_PATH)
        self.mouse.start()
        for sig in (signal.SIGINT, signal.SIGTERM):
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, sig, self.quit)
        Gtk.main()


LOCK_PATH = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "mxring.lock")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s", datefmt="%H:%M:%S")
    lock = open(LOCK_PATH, "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)  # only one daemon may own the button
    except BlockingIOError:
        sys.exit("mxring is already running")
    if os.environ.get("XDG_SESSION_TYPE") == "wayland":
        log.warning("Wayland session: overlay position and key actions need X11 (choose an Xorg session at login)")
    App().run()


if __name__ == "__main__":
    main()
