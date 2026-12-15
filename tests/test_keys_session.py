import unittest

from mxring.config import default_items
from mxring.keys import keysym_name, linux_code, parse_combo
from mxring.session import choose


class KeysTest(unittest.TestCase):
    def test_parse_and_aliases(self):
        self.assertEqual(parse_combo("Ctrl+Shift+T"), ["ctrl", "shift", "t"])
        self.assertEqual(parse_combo("control+alt+Up"), ["ctrl", "alt", "up"])
        self.assertEqual(parse_combo("win+Escape"), ["super", "esc"])

    def test_unknown_key(self):
        with self.assertRaisesRegex(ValueError, "unknown key 'foo'"):
            parse_combo("ctrl+foo")

    def test_codes(self):
        # values from linux/input-event-codes.h
        self.assertEqual([linux_code(k) for k in ("ctrl", "c", "v", "z", "t", "f12", "0", "1", "super", "print")],
                         [29, 46, 47, 44, 20, 88, 11, 2, 125, 99])
        self.assertEqual(keysym_name("pageup"), "Prior")

    def test_default_items_use_known_keys(self):
        for desktop in ("X-Cinnamon", "ubuntu:GNOME", "KDE"):
            for item in default_items(desktop):
                if item["action"]["type"] == "keys":
                    parse_combo(item["action"]["keys"])


class SessionTest(unittest.TestCase):
    def test_x11(self):
        s = choose({}, {"XDG_SESSION_TYPE": "x11"})
        self.assertEqual((s.session, s.keys, s.position, s.connection), ("x11", "xtest", "pointer", "auto"))

    def test_wayland(self):
        s = choose({"keys": "auto"}, {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-0"})
        self.assertEqual((s.session, s.keys, s.position), ("wayland", "uinput", "center"))

    def test_override(self):
        s = choose({"keys": "uinput", "position": "center", "connection": "bolt"}, {"XDG_SESSION_TYPE": "x11"})
        self.assertEqual((s.keys, s.position, s.connection), ("uinput", "center", "bolt"))


if __name__ == "__main__":
    unittest.main()
