"""Pure selection logic for the ring (no I/O, unit-tested in tests/test_ring.py).

While the button is held the mouse reports relative movement (dx, dy).
We accumulate it into a vector, capped at `radius` so changing direction feels instant,
and map the vector's angle to one of `count` sectors. Item 0 is at the top, clockwise.
Inside `dead_zone` nothing is selected (release there = cancel).
"""

from __future__ import annotations

import math


class RingSelector:
    def __init__(self, count: int, dead_zone: float = 60, radius: float = 150, spike: int = 250):
        self.count = count
        self.dead_zone = dead_zone
        self.radius = radius
        self.spike = spike  # single steps larger than this are glitches and ignored
        self.reset()

    def reset(self) -> None:
        self.x = 0.0
        self.y = 0.0
        self.selected: int | None = None

    def feed(self, dx: int, dy: int) -> bool:
        """Add movement. Returns True if the selected item changed."""
        if max(abs(dx), abs(dy)) > self.spike:
            return False
        self.x += dx
        self.y += dy
        length = math.hypot(self.x, self.y)
        if length > self.radius:
            self.x *= self.radius / length
            self.y *= self.radius / length
            length = self.radius
        new = self._sector() if length >= self.dead_zone else None
        changed = new != self.selected
        self.selected = new
        return changed

    def _sector(self) -> int:
        angle = math.atan2(self.x, -self.y)  # 0 = up, grows clockwise (screen y points down)
        width = 2 * math.pi / self.count
        return int(((angle + width / 2) % (2 * math.pi)) // width) % self.count
