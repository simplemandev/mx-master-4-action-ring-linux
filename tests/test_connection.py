import tempfile
import unittest
from pathlib import Path

from mxring.connection import find_bluetooth, find_bolt_receivers, find_slot, list_hidraw
from mxring.hidpp import HidppError
from tests.fake_receiver import FakeReceiver

HIDPP_DESC = bytes.fromhex("06 00 ff 09 01 a1 01 85 10".replace(" ", ""))
# real Bolt touchpad interface fragment: contains 06 00 ff but is not HID++
TOUCHPAD_DESC = bytes.fromhex("050d0905a10185280922" "26ff000600ff09c5b102c0")
MOUSE_DESC = bytes.fromhex("05 01 09 02 a1 01".replace(" ", ""))


def make_sysfs(root: Path, nodes: dict[str, tuple[str, str, bytes]]) -> None:
    for node, (hid_id, name, desc) in nodes.items():
        d = root / node / "device"
        d.mkdir(parents=True)
        (d / "uevent").write_text(f"HID_ID={hid_id}\nHID_NAME={name}\n")
        (d / "report_descriptor").write_bytes(desc)


class DiscoveryTest(unittest.TestCase):
    def test_finds_bluetooth_and_bolt_hidpp_interface(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_sysfs(root, {
                "hidraw0": ("0003:000004F3:00003283", "Touchpad", MOUSE_DESC),
                "hidraw1": ("0003:0000046D:0000C548", "Logitech USB Receiver", MOUSE_DESC),
                "hidraw2": ("0003:0000046D:0000C548", "Logitech USB Receiver", HIDPP_DESC),
                "hidraw5": ("0003:0000046D:0000C548", "Logitech USB Receiver", TOUCHPAD_DESC),
                "hidraw7": ("0005:0000046D:0000B042", "Logitech MX Master 4", HIDPP_DESC),
            })
            nodes = list_hidraw(root)
            self.assertEqual(find_bluetooth(nodes), "/dev/hidraw7")
            self.assertEqual(find_bolt_receivers(nodes), ["/dev/hidraw2"])

    def test_bolt_child_node_is_not_taken_for_bluetooth(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_sysfs(root, {"hidraw3": ("0003:0000046D:0000B042", "Logitech MX Master 4", HIDPP_DESC)})
            self.assertIsNone(find_bluetooth(list_hidraw(root)))


class BoltSlotTest(unittest.TestCase):
    def test_finds_mouse_slot_skipping_empty_and_other_devices(self):
        rx = FakeReceiver({2: "MX Keys S", 3: "MX Master 4"})
        rx.start()
        dev = find_slot("/dev/fake", opener=rx.opener)
        self.assertIsNotNone(dev)
        self.assertEqual(dev.device_index, 3)
        self.assertEqual(dev.name(), "MX Master 4")
        dev.close()

    def test_no_mouse_returns_none(self):
        rx = FakeReceiver({1: "MX Keys S"})
        rx.start()
        self.assertIsNone(find_slot("/dev/fake", opener=rx.opener))

    def test_hidpp20_error_is_raised_not_timed_out(self):
        rx = FakeReceiver({1: "MX Master 4"})
        rx.start()
        dev = rx.opener("/dev/fake", 1)
        with self.assertRaisesRegex(HidppError, "device error 0x02"):
            dev.request(0x09, 0x20, timeout=1.0)
        dev.close()


if __name__ == "__main__":
    unittest.main()
