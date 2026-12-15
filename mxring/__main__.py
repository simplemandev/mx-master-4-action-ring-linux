"""Entry point: `python3 -m mxring`.

Detects the session (X11 / Wayland) and picks backends before GTK is loaded,
then starts the daemon. The mouse connection (Bluetooth / Bolt) is found by the daemon
and re-found automatically after reconnects.
"""

from __future__ import annotations

import fcntl
import logging
import os
import sys

from . import session
from .config import CONFIG_PATH, load_config

LOCK_PATH = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "mxring.lock")
log = logging.getLogger("mxring")


def main() -> None:
    logging.basicConfig(level=os.environ.get("MXRING_LOG", "INFO"),
                        format="%(asctime)s %(name)s: %(message)s", datefmt="%H:%M:%S")
    lock = open(LOCK_PATH, "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)  # only one daemon may own the button
    except BlockingIOError:
        sys.exit("mxring is already running")

    cfg = load_config()
    setup = session.choose(cfg["platform"])
    session.prepare_gtk(setup)
    log.info("config: %s", CONFIG_PATH)
    log.info("setup: %s (desktop=%s)", setup.describe(), os.environ.get("XDG_CURRENT_DESKTOP", "?"))

    from .daemon import App  # imports Gtk: must come after prepare_gtk()

    App(cfg, setup).run()


if __name__ == "__main__":
    main()
