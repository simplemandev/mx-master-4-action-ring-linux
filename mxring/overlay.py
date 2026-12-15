"""Transparent, click-through ring window drawn with cairo (GTK3, X11)."""

from __future__ import annotations

import math

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk  # noqa: E402

OUTER = 140  # ring outer radius, px
INNER = 52   # ring inner radius
ICON = 32
SIZE = 2 * OUTER + 20

BG = (0.13, 0.14, 0.17, 0.92)
SEGMENT = (0.22, 0.23, 0.27, 0.95)
ACTIVE = (0.18, 0.55, 0.95, 0.95)
TEXT = (0.95, 0.95, 0.97, 1.0)


class RingOverlay(Gtk.Window):
    def __init__(self, items: list[dict]):
        super().__init__(type=Gtk.WindowType.POPUP)
        self.items = items
        self.selected: int | None = None
        self.vector = (0.0, 0.0, 1.0)  # x, y, radius — position of the "virtual pointer" dot
        self._icons: dict[str, object] = {}
        self._frames: dict[int | None, cairo.ImageSurface] = {}  # pre-rendered ring per selected item
        self._frames_items: list[dict] | None = None

        self.set_app_paintable(True)
        self.set_default_size(SIZE, SIZE)
        self.set_keep_above(True)
        visual = self.get_screen().get_rgba_visual()
        if visual:
            self.set_visual(visual)
        self.connect("draw", self._on_draw)
        self.connect("realize", lambda w: w.input_shape_combine_region(cairo.Region()))  # click-through

    # --- public API (call from the GTK thread) --------------------------------

    def show_ring(self, position: str = "pointer") -> None:
        """position: "pointer" = centered on the cursor (X11), "center" = center of the primary monitor."""
        self.selected = None
        self.vector = (0.0, 0.0, 1.0)
        display = Gdk.Display.get_default()
        if position == "pointer":
            _screen, px, py = display.get_default_seat().get_pointer().get_position()[0:3]
            geo = display.get_monitor_at_point(px, py).get_geometry()
        else:
            monitor = display.get_primary_monitor() or display.get_monitor(0)
            geo = monitor.get_geometry()
            px, py = geo.x + geo.width // 2, geo.y + geo.height // 2
        x = min(max(px - SIZE // 2, geo.x), geo.x + geo.width - SIZE)
        y = min(max(py - SIZE // 2, geo.y), geo.y + geo.height - SIZE)
        self.move(x, y)
        self.show_all()
        self.queue_draw()

    def update(self, selected: int | None, x: float, y: float, radius: float) -> None:
        self.selected = selected
        self.vector = (x, y, radius)
        self.queue_draw()

    # --- drawing -------------------------------------------------------------

    def _icon(self, name: str):
        if name not in self._icons:
            try:
                self._icons[name] = Gtk.IconTheme.get_default().load_icon(name, ICON, Gtk.IconLookupFlags.FORCE_SIZE)
            except Exception:
                self._icons[name] = None
        return self._icons[name]

    def _on_draw(self, _widget, cr) -> bool:
        # The ring only changes when the selection changes, so it is rendered once per selected item
        # and cached; each frame just copies it and draws the pointer dot (cheap at ~60 events/s).
        if self._frames_items is not self.items:
            self._frames = {}
            self._frames_items = self.items
        frame = self._frames.get(self.selected)
        if frame is None:
            frame = cairo.ImageSurface(cairo.FORMAT_ARGB32, SIZE, SIZE)
            self._render_ring(cairo.Context(frame))
            self._frames[self.selected] = frame
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_surface(frame, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)

        c = SIZE / 2
        x, y, radius = self.vector
        scale = (INNER - 10) / radius
        cr.arc(c + x * scale, c + y * scale, 3.5, 0, 2 * math.pi)
        cr.set_source_rgba(*ACTIVE)
        cr.fill()
        return False

    def _render_ring(self, cr) -> None:
        c = SIZE / 2
        n = len(self.items)
        width = 2 * math.pi / n
        for i, item in enumerate(self.items):
            # angle 0 = up; cairo's 0 = right, so shift by -90°
            start = -math.pi / 2 + i * width - width / 2 + 0.02
            end = start + width - 0.04
            cr.new_path()
            cr.arc(c, c, OUTER, start, end)
            cr.arc_negative(c, c, INNER, end, start)
            cr.close_path()
            cr.set_source_rgba(*(ACTIVE if i == self.selected else SEGMENT))
            cr.fill()

            mid = start - 0.02 + width / 2
            r = (OUTER + INNER) / 2
            ix, iy = c + r * math.cos(mid), c + r * math.sin(mid)
            pixbuf = self._icon(item.get("icon", ""))
            if pixbuf:
                Gdk.cairo_set_source_pixbuf(cr, pixbuf, ix - ICON / 2, iy - ICON / 2)
                cr.paint()
            else:
                self._text(cr, item["label"][:2], ix, iy, 16)

        # center: selected label + pointer dot
        cr.arc(c, c, INNER - 6, 0, 2 * math.pi)
        cr.set_source_rgba(*BG)
        cr.fill()
        label = self.items[self.selected]["label"] if self.selected is not None else "✕"
        self._text(cr, label, c, c, 11 if self.selected is not None else 18)

    @staticmethod
    def _text(cr, text: str, x: float, y: float, size: float) -> None:
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(size)
        ext = cr.text_extents(text)
        cr.move_to(x - ext.width / 2 - ext.x_bearing, y - ext.height / 2 - ext.y_bearing)
        cr.set_source_rgba(*TEXT)
        cr.show_text(text)
