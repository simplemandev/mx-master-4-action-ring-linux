import unittest

from mxring.ring import RingSelector


def moved(sel, dx, dy, steps=20):
    for _ in range(steps):
        sel.feed(dx, dy)
    return sel.selected


class RingSelectorTest(unittest.TestCase):
    def test_directions_with_eight_items(self):
        cases = {(0, -10): 0, (10, -10): 1, (10, 0): 2, (10, 10): 3,
                 (0, 10): 4, (-10, 10): 5, (-10, 0): 6, (-10, -10): 7}
        for (dx, dy), expected in cases.items():
            with self.subTest(dx=dx, dy=dy):
                self.assertEqual(moved(RingSelector(8), dx, dy), expected)

    def test_dead_zone_selects_nothing(self):
        self.assertIsNone(moved(RingSelector(8), 1, 0, steps=30))

    def test_spike_is_ignored(self):
        sel = RingSelector(8)
        self.assertFalse(sel.feed(255, -594))
        self.assertIsNone(sel.selected)

    def test_vector_is_capped_so_direction_change_is_fast(self):
        sel = RingSelector(8, radius=150)
        moved(sel, 10, 0, steps=100)          # far to the right
        self.assertEqual(moved(sel, 0, -10, steps=25), 0)  # 250 up is enough to switch to top

    def test_returning_to_center_cancels(self):
        sel = RingSelector(8, radius=150)
        moved(sel, 10, 0, steps=15)
        self.assertEqual(sel.selected, 2)
        moved(sel, -10, 0, steps=12)
        self.assertIsNone(sel.selected)

    def test_feed_reports_change(self):
        sel = RingSelector(4)
        changes = sum(sel.feed(10, 0) for _ in range(20))
        self.assertEqual(changes, 1)


if __name__ == "__main__":
    unittest.main()
