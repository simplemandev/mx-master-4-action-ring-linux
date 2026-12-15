#!/bin/sh
# Remove autostart, stop the daemon, remove the udev rule (asks for sudo).
pkill -f "python3 -u -m mxring" || true
rm -f "$HOME/.config/autostart/mxring.desktop"
sudo rm -f /etc/udev/rules.d/70-mx-master-4.rules /etc/modules-load.d/mxring-uinput.conf && sudo udevadm control --reload
echo "Removed. Config kept in ~/.config/mxring/"
