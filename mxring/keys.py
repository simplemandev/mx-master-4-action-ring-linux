"""Key names used in config ("ctrl+shift+t") and their codes for both backends.

  * X11 backend (XTest) needs X keysym names.
  * uinput backend (works on Wayland and X11) needs Linux key codes (linux/input-event-codes.h).
"""

from __future__ import annotations

# name -> (X keysym name, Linux key code)
_SPECIAL = {
    "ctrl": ("Control_L", 29), "alt": ("Alt_L", 56), "shift": ("Shift_L", 42), "super": ("Super_L", 125),
    "altgr": ("ISO_Level3_Shift", 100),
    "enter": ("Return", 28), "esc": ("Escape", 1), "tab": ("Tab", 15), "space": ("space", 57),
    "backspace": ("BackSpace", 14), "delete": ("Delete", 111), "insert": ("Insert", 110),
    "home": ("Home", 102), "end": ("End", 107), "pageup": ("Prior", 104), "pagedown": ("Next", 109),
    "up": ("Up", 103), "down": ("Down", 108), "left": ("Left", 105), "right": ("Right", 106),
    "print": ("Print", 99), "capslock": ("Caps_Lock", 58),
    "minus": ("minus", 12), "equal": ("equal", 13), "comma": ("comma", 51), "period": ("period", 52),
    "slash": ("slash", 53), "backslash": ("backslash", 43), "semicolon": ("semicolon", 39),
    "apostrophe": ("apostrophe", 40), "grave": ("grave", 41),
    "bracketleft": ("bracketleft", 26), "bracketright": ("bracketright", 27),
    "volumeup": ("XF86AudioRaiseVolume", 115), "volumedown": ("XF86AudioLowerVolume", 114),
    "mute": ("XF86AudioMute", 113), "playpause": ("XF86AudioPlay", 164),
    "nexttrack": ("XF86AudioNext", 163), "prevtrack": ("XF86AudioPrev", 165),
}

ALIASES = {
    "control": "ctrl", "win": "super", "meta": "super", "return": "enter", "escape": "esc",
    "del": "delete", "ins": "insert", "pgup": "pageup", "pgdown": "pagedown", "prior": "pageup", "next": "pagedown",
    "dot": "period", "printscreen": "print",
}

_LETTERS = "qwertyuiop" + "asdfghjkl" + "zxcvbnm"
_LETTER_CODES = list(range(16, 26)) + list(range(30, 39)) + list(range(44, 51))
_DIGIT_CODES = {str(d): (11 if d == 0 else d + 1) for d in range(10)}
_F_CODES = {i: c for i, c in zip(range(1, 13), [59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 87, 88])}

KEYS: dict[str, tuple[str, int]] = dict(_SPECIAL)
KEYS.update({ch: (ch, code) for ch, code in zip(_LETTERS, _LETTER_CODES)})
KEYS.update({d: (d, code) for d, code in _DIGIT_CODES.items()})
KEYS.update({f"f{i}": (f"F{i}", code) for i, code in _F_CODES.items()})


def parse_combo(combo: str) -> list[str]:
    """'Ctrl+Shift+T' -> ['ctrl', 'shift', 't']. Raises ValueError for unknown keys."""
    names = []
    for part in combo.split("+"):
        name = part.strip().lower()
        name = ALIASES.get(name, name)
        if name not in KEYS:
            raise ValueError(f"unknown key '{part.strip()}' in '{combo}'")
        names.append(name)
    return names


def keysym_name(name: str) -> str:
    return KEYS[name][0]


def linux_code(name: str) -> int:
    return KEYS[name][1]
