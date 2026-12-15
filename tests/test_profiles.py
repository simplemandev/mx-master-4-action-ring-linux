import unittest

from mxring.config import DEFAULT_CONFIG, default_items, default_profiles, select_profile
from mxring.keys import parse_combo
from mxring.windows import WindowInfo


def cfg_with(profiles):
    return {**DEFAULT_CONFIG, "items": default_items("X-Cinnamon"), "profiles": profiles}


class ProfileTest(unittest.TestCase):
    def setUp(self):
        self.cfg = cfg_with(default_profiles())

    def pick(self, instance, wm_class):
        return select_profile(self.cfg, WindowInfo(instance, wm_class, "title"))["name"]

    def test_real_window_classes_from_users_desktop(self):
        self.assertEqual(self.pick("Navigator", "firefox"), "Браузер")
        self.assertEqual(self.pick("jetbrains-idea", "jetbrains-idea"), "IDE")
        self.assertEqual(self.pick("jetbrains-studio", "jetbrains-studio"), "IDE")
        self.assertEqual(self.pick("gnome-terminal-server", "Gnome-terminal"), "Терминал")
        self.assertEqual(self.pick("spotify", "Spotify"), "Медиа")
        self.assertEqual(self.pick("vlc", "vlc"), "Медиа")
        self.assertEqual(self.pick("nemo", "Nemo"), "default")

    def test_no_window_gives_default(self):
        self.assertEqual(select_profile(self.cfg, None)["name"], "default")

    def test_first_match_wins_and_overrides_merge(self):
        cfg = cfg_with([
            {"name": "A", "apps": ["firefox"], "items": [{"label": "x", "action": {}}], "haptics": {"hover": None}},
            {"name": "B", "apps": ["fire*"], "items": [{"label": "y", "action": {}}]},
        ])
        ring = select_profile(cfg, WindowInfo("Navigator", "firefox", ""))
        self.assertEqual(ring["name"], "A")
        self.assertIsNone(ring["haptics"]["hover"])
        self.assertEqual(ring["haptics"]["confirm"], DEFAULT_CONFIG["haptics"]["confirm"])
        self.assertEqual(ring["gesture"], DEFAULT_CONFIG["gesture"])

    def test_profile_without_items_falls_back(self):
        cfg = cfg_with([{"name": "empty", "apps": ["firefox"], "items": []}])
        self.assertEqual(select_profile(cfg, WindowInfo("Navigator", "firefox", ""))["name"], "default")

    def test_all_default_profile_keys_are_valid(self):
        for prof in default_profiles():
            for item in prof["items"]:
                with self.subTest(profile=prof["name"], item=item["label"]):
                    parse_combo(item["action"]["keys"])


if __name__ == "__main__":
    unittest.main()
