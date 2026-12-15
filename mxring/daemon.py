"""MX Ring daemon.

Threads:
  * GTK main thread  - draws the overlay and runs actions.
  * mouse thread     - reads HID++ events, runs RingSelector, sends haptics,
                       and hands UI updates to GTK via GLib.idle_add.

Import this module only after session.prepare_gtk() (it imports Gtk).
"""

from __future__ import annotations

import logging
import signal
import struct
import threading
import time

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

from .actions import Executor  # noqa: E402
from .config import CONFIG_PATH, load_config, select_profile  # noqa: E402
from .connection import connect, find_bluetooth, list_hidraw  # noqa: E402
from .hidpp import F_REPROG_CONTROLS_V4, F_WIRELESS_STATUS, RECEIVER_CONNECTION, HidppDevice, HidppError  # noqa: E402
from .mouse import Controls, Haptics  # noqa: E402
from .overlay import RingOverlay  # noqa: E402
from .ring import RingSelector  # noqa: E402
from .session import SessionSetup  # noqa: E402
from .windows import make_active_window  # noqa: E402

ACTION_RING_CID = 0x01A0
LINK_LOST = 0x40  # bit in the first parameter byte of a receiver 0x41 notification

log = logging.getLogger("mxring")


class MouseThread(threading.Thread):
    def __init__(self, app: "App"):
        super().__init__(daemon=True, name="mouse")
        self.app = app
        self.dev: HidppDevice | None = None
        self.stop = threading.Event()
        self.active_window = make_active_window(app.setup.session)

    def run(self) -> None:
        missing_logged = False
        while not self.stop.is_set():
            try:
                conn = connect(self.app.setup.connection)
            except OSError as e:
                log.error("cannot open mouse: %s (udev rule installed? see README)", e)
                conn = None
            if not conn:
                if not missing_logged:
                    log.info("MX Master 4 not found (Bluetooth or Bolt), waiting...")
                    missing_logged = True
                time.sleep(3)
                continue
            missing_logged = False
            self.dev = conn.device
            try:
                log.info("connected: %s", conn.describe())
                self._session(conn.device, conn.kind)
            except (OSError, HidppError) as e:
                log.info("mouse disconnected: %s", e)
            finally:
                GLib.idle_add(self.app.on_cancel)
                try:
                    conn.device.close()
                except OSError:
                    pass
                self.dev = None
            time.sleep(1)

    def _divert(self, controls: Controls, attempts: int = 5) -> bool:
        for i in range(attempts):
            try:
                controls.divert(ACTION_RING_CID, True, raw_xy=True)
                log.info("Action Ring button diverted")
                return True
            except HidppError as e:
                log.debug("divert attempt %d failed: %s", i + 1, e)
                time.sleep(0.5)
        log.warning("could not divert the Action Ring button (mouse asleep?)")
        return False

    def _session(self, dev: HidppDevice, kind: str) -> None:
        controls = Controls(dev)
        haptics = Haptics(dev)
        status_idx = dev.feature_index(F_WIRELESS_STATUS)
        haptics.supported_waveforms()  # warms up the feature index cache
        self._divert(controls)

        ring = select_profile(self.app.cfg, None)
        sel = RingSelector(len(ring["items"]), **ring["gesture"])
        held = False
        moves = 0
        last_bt_check = time.monotonic()

        def pulse(name_key: str) -> None:
            name = ring["haptics"].get(name_key)
            if name:
                haptics.pulse(name, wait=False)

        while not self.stop.is_set():
            pkt = dev.next_event(0.5)
            if pkt is None:
                # On Bolt, notice when the mouse was switched to Bluetooth (Easy-Switch) and move over
                if kind == "bolt" and not held and self.app.setup.connection == "auto" \
                        and time.monotonic() - last_bt_check > 5:
                    last_bt_check = time.monotonic()
                    if find_bluetooth(list_hidraw()):
                        log.info("mouse appeared on Bluetooth, switching")
                        return
                continue
            if pkt.feature_index == RECEIVER_CONNECTION:  # Bolt: mouse woke up or went away
                if pkt.data[0] & LINK_LOST:
                    log.info("Bolt link lost (mouse asleep or switched)")
                    held = False
                    GLib.idle_add(self.app.on_cancel)
                else:
                    log.info("Bolt link up, re-diverting")
                    time.sleep(0.3)
                    self._divert(controls)
                continue
            if status_idx and pkt.feature_index == status_idx:  # mouse woke up / reconnected
                log.info("device status changed, re-diverting")
                self._divert(controls)
                continue
            ev = controls.parse_event(pkt)
            if not ev:
                continue
            ev_kind, value = ev
            if ev_kind == "buttons":
                pressed = ACTION_RING_CID in value
                if pressed and not held:
                    held = True
                    moves = 0
                    window = self.active_window.get()
                    ring = select_profile(self.app.reload_if_changed(), window)
                    log.debug("ring opened: profile=%s window=%s", ring["name"], window)
                    sel = RingSelector(len(ring["items"]), **ring["gesture"])
                    pulse("open")
                    GLib.idle_add(self.app.on_open, ring["items"])
                elif not pressed and held:
                    held = False
                    log.debug("ring closed: %d move events, selected=%s", moves, sel.selected)
                    if sel.selected is not None:
                        pulse("confirm")
                        GLib.idle_add(self.app.on_confirm, ring["items"][sel.selected])
                    else:
                        pulse("cancel")
                        GLib.idle_add(self.app.on_cancel)
            elif ev_kind == "move" and held:
                moves += 1
                if sel.feed(*value) and sel.selected is not None:
                    pulse("hover")
                self.app.post_move(sel.selected, sel.x, sel.y, sel.radius)

    def restore(self) -> None:
        """Give the button back to the system on exit."""
        dev = self.dev
        if dev:
            try:  # fire-and-forget: the mouse thread owns reading, so don't wait for a reply here
                dev.send(dev.feature_index(F_REPROG_CONTROLS_V4), 0x30, struct.pack("!HBH", ACTION_RING_CID, 0x22, 0))
            except (OSError, HidppError):
                pass


class App:
    def __init__(self, cfg: dict, setup: SessionSetup):
        self.cfg = cfg
        self.setup = setup
        self._mtime = CONFIG_PATH.stat().st_mtime
        self.overlay = RingOverlay(cfg["items"])
        self.executor = Executor(setup.keys)
        self.mouse = MouseThread(self)
        self._move_state = None  # latest movement, drawn by at most one queued GTK callback
        self._move_lock = threading.Lock()

    def reload_if_changed(self) -> dict:
        """Re-read the config if the file changed since last time. Keeps the old one if the new is broken."""
        try:
            mtime = CONFIG_PATH.stat().st_mtime
            if mtime != self._mtime:
                self._mtime = mtime
                self.cfg = load_config()
                log.info("config reloaded: %d items, %d profiles", len(self.cfg["items"]), len(self.cfg["profiles"]))
        except Exception as e:
            log.error("config not reloaded, fix %s: %s", CONFIG_PATH, e)
        return self.cfg

    def on_open(self, items: list[dict]) -> bool:
        self.overlay.items = items
        self.overlay.show_ring(self.setup.position)
        return False

    def post_move(self, selected, x, y, radius) -> None:
        """Called from the mouse thread. Coalesces bursts of movement into one redraw."""
        with self._move_lock:
            schedule = self._move_state is None
            self._move_state = (selected, x, y, radius)
        if schedule:
            GLib.idle_add(self.on_move)

    def on_move(self) -> bool:
        with self._move_lock:
            state, self._move_state = self._move_state, None
        if state:
            self.overlay.update(*state)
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
        self.mouse.start()
        for sig in (signal.SIGINT, signal.SIGTERM):
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, sig, self.quit)
        Gtk.main()
