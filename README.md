# MX Ring — Action Ring with haptic feedback for Logitech MX Master 4 on Linux

**English** | [Русский](README.ru.md)

An alternative to the Action Ring from Logi Options+. Hold the button on the thumb rest and a ring of
actions appears. Move the mouse toward an item and the mouse answers with a haptic tick when the
selection changes. Release the button and the action runs.

The daemon talks to the mouse directly over Logitech HID++ (`/dev/hidraw`). Solaar and logiops are not
needed, but they can run side by side.

## Requirements

| What | Why |
|---|---|
| **Python 3.10+** | the daemon is written in Python, no pip packages |
| **GTK 3 via PyGObject** (+ pycairo) | draws the ring |
| **python-xlib** | key actions on X11 (XTest) |
| **udev rule** `udev/70-mx-master-4.rules` | access to the mouse (`/dev/hidraw*`) and to `/dev/uinput` without sudo |
| MX Master 4 over **Bluetooth** or a **Logi Bolt** receiver | |

Install the packages:
```
# Debian / Ubuntu / Linux Mint
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 python3-xlib
# Fedora
sudo dnf install python3-gobject gtk3 python3-cairo python3-xlib
# Arch
sudo pacman -S python-gobject gtk3 python-cairo python-xlib
```

## Logs

**`~/.cache/mxring.log`** (when started by autostart or `mxring.sh`).
On start the daemon writes what it picked, e.g.
```
setup: session=wayland keys=uinput ring=center connection=auto (desktop=ubuntu:GNOME)
connected: Bolt receiver /dev/hidraw2, slot 1
```
More detail: `MXRING_LOG=DEBUG ./mxring.sh`.

## Installation

```
./install.sh
```
It:
1. checks the requirements;
2. installs the udev rule (asks for the sudo password once) and loads the `uinput` module;
3. adds autostart on login (`~/.config/autostart/mxring.desktop`).

Start right away without logging out: `setsid ./mxring.sh &`.
If the mouse is still "No access", turn it off and on once.

Uninstall: `./uninstall.sh` (your settings in `~/.config/mxring/` are kept).

## Automatic setup on start

The daemon detects everything itself; each choice can be overridden in `config.json` → `"platform"`.

| | X11 (Mint Cinnamon, Ubuntu on Xorg, …) | Wayland (Ubuntu GNOME default, KDE, …) |
|---|---|---|
| Key actions | XTest | `/dev/uinput` virtual keyboard |
| Ring position | under the cursor | center of the primary screen (Wayland does not reveal the cursor position) |
| Ring window | GTK on X11 | GTK through XWayland |

Connection: Bluetooth first, then a Bolt receiver (the mouse's slot is found by name).
After sleep, reconnect or an Easy-Switch between Bluetooth and Bolt the daemon reconnects by itself.

```json
"platform": {"keys": "auto", "position": "auto", "connection": "auto"}
```
- `keys`: `auto` | `xtest` | `uinput`
- `position`: `auto` | `pointer` | `center`
- `connection`: `auto` | `bluetooth` | `bolt`

## Usage

| Action | Result |
|---|---|
| Hold the thumb-rest button | the ring appears, light haptic tick, the cursor stays still |
| Move toward an item | it highlights, short tick on each change |
| Release | the action runs, stronger tick |
| Move back to the center (✕) and release | cancel |

## Configuration

`~/.config/mxring/config.json` is created on first start (default items depend on the desktop).
**Changes apply on the next button press**, no restart needed. If the JSON is broken, the old settings
stay active and the error goes to the log.

### Items (`items`)
Clockwise from the top, any number of items.
```json
{"label": "Copy", "icon": "edit-copy", "action": {"type": "keys", "keys": "ctrl+c"}}
```
- `label` — shown in the ring center while hovered.
- `icon` — icon name from the theme (`edit-copy`, `firefox`, `utilities-terminal`…); if missing, the first letters of the label are shown.
- `action`:
  - `{"type": "keys", "keys": "ctrl+shift+t"}` — key combo. Names: `ctrl alt shift super altgr enter esc tab space
    backspace delete insert home end pageup pagedown up down left right print capslock`, `f1`–`f12`, `a`–`z`, `0`–`9`,
    `minus equal comma period slash backslash semicolon apostrophe grave bracketleft bracketright`,
    `volumeup volumedown mute playpause nexttrack prevtrack`.
  - `{"type": "command", "command": "firefox"}` — any shell command.

### Per-application profiles (`profiles`)
A different ring for each application (X11 only; on Wayland the active window is not available, so the
default `items` are used). Profiles are checked in order, the first match wins; no match → top-level `items`.
```json
"profiles": [
  {"name": "Browser", "apps": ["firefox", "google-chrome", "chromium*"], "items": [
    {"label": "New tab", "icon": "tab-new", "action": {"type": "keys", "keys": "ctrl+t"}},
    {"label": "Close tab", "icon": "window-close", "action": {"type": "keys", "keys": "ctrl+w"}}
  ], "haptics": {"hover": "WHISPER_COLLISION"}}
]
```
- `apps` — window classes (WM_CLASS, instance or class), case-insensitive, wildcards allowed (`jetbrains-*`).
  Find the class of a window: `python3 -m tools.probe window`, then click into the window within 5 seconds.
- `haptics`, `gesture` — optional, override only the given keys for this profile.
- New configs come with example profiles: browser, IDE (IntelliJ / Android Studio), terminal, media (Spotify, VLC).

### Haptics (`haptics`)
```json
"haptics": {"open": "WHISPER_COLLISION", "hover": "SUBTLE_COLLISION", "confirm": "DAMP_STATE_CHANGE", "cancel": null}
```
`null` = no feedback. Waveforms: `SHARP_STATE_CHANGE DAMP_STATE_CHANGE SHARP_COLLISION DAMP_COLLISION SUBTLE_COLLISION
WHISPER_COLLISION HAPPY_ALERT ANGRY_ALERT COMPLETED SQUARE WAVE FIREWORK MAD KNOCK JINGLE RINGING`.
Try one: `python3 -m tools.probe pulse KNOCK`; all of them: `python3 -m tools.probe pulse-all`.

### Sensitivity (`gesture`)
- `dead_zone` (60) — how far to move before an item is selected.
- `radius` (150) — how fast the selection follows a change of direction (smaller = snappier).

## Troubleshooting

- Log: `~/.cache/mxring.log`.
- Restart: `pkill -f "m mxring"; setsid ./mxring.sh &`.
- Mouse info (connection, features, buttons, haptics): `python3 -m tools.probe info`.
- Watch button events: `python3 -m tools.probe listen 01A0` (Ctrl+C to stop).
- Which profile a window gets: `python3 -m tools.probe window`.
- `No access to /dev/hidrawN` — the udev rule is not applied yet: turn the mouse off and on.
- `no access to /dev/uinput` (Wayland) — run `./install.sh` again and log out/in.
- The cursor lags sometimes (also without MX Ring) — often Bluetooth adapter autosuspend:
  `echo "options btusb enable_autosuspend=0" | sudo tee /etc/modprobe.d/btusb-no-autosuspend.conf`, then reboot.
  A Bolt receiver avoids the problem altogether.

## Status

| | Status |
|---|---|
| Mint 22.1 Cinnamon, X11, Bluetooth | tested on hardware |
| Bolt receiver (Mint 22.1, X11) | tested on hardware: auto-switch Bluetooth ↔ Bolt via Easy-Switch, ring, haptics |
| Wayland (Ubuntu GNOME) | implemented; not yet tried on a real Wayland session |

## Project layout

```
mxring/hidpp.py       HID++ 2.0 over hidraw (requests, replies, errors, notifications)
mxring/connection.py  find the mouse: Bluetooth or Bolt receiver slot
mxring/mouse.py       haptics (feature 0x19B0) and button diversion (feature 0x1B04)
mxring/ring.py        item selection from mouse movement (pure logic, tested)
mxring/session.py     X11 / Wayland detection and backend choice
mxring/keys.py        key names -> X keysyms and Linux key codes
mxring/actions.py     run actions: XTest or uinput for keys, subprocess for commands
mxring/uinput.py      virtual keyboard via /dev/uinput
mxring/overlay.py     transparent ring window (GTK3 + cairo)
mxring/config.py      config, per-desktop defaults, profile selection
mxring/windows.py     active window detection (X11) for profiles
mxring/daemon.py      the daemon: mouse thread + GTK main thread
tools/probe.py        diagnostics
NOTES.md              protocol findings on the real mouse (in Russian)
```
Tests: `python3 -m unittest -v`.

How it works: the daemon temporarily *diverts* the Action Ring button (control ID `0x01A0`) together with
mouse movement (rawXY). While the button is held, the mouse sends the press and the movement as HID++
notifications instead of moving the cursor. A haptic tick is one HID++ command `0x19B0/0x40 <waveform>`.
HID++ protocol details were learned from the [Solaar](https://github.com/pwr-Solaar/Solaar) source code.

## Disclaimer

This is an unofficial project. It is not affiliated with or endorsed by Logitech. "Logitech", "MX Master",
"Logi Bolt" and "Logi Options+" are trademarks of Logitech.

The software is provided as is, without warranty of any kind. Use it at your own risk.
The installer adds a udev rule that gives your user access to `/dev/uinput` and to the mouse's
`/dev/hidraw*` device.
