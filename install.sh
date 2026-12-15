#!/bin/sh
# Install MX Ring for the current user: udev rule (asks for sudo once) + autostart on login.
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"

echo "1/3 Checking dependencies"
python3 -c 'import gi; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk; import cairo, Xlib' 2>/dev/null || {
    echo "   Missing packages. On Debian/Ubuntu/Mint run:"
    echo "   sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 python3-xlib"
    exit 1
}

echo "2/3 udev rule (mouse access without sudo)"
if ! cmp -s "$DIR/udev/70-mx-master-4.rules" /etc/udev/rules.d/70-mx-master-4.rules 2>/dev/null; then
    sudo cp "$DIR/udev/70-mx-master-4.rules" /etc/udev/rules.d/
    sudo udevadm control --reload
    sudo udevadm trigger --action=change --subsystem-match=hidraw
    echo "   installed; if the mouse is still not accessible, turn it off and on"
else
    echo "   already installed"
fi

echo "3/3 Autostart on login"
mkdir -p "$HOME/.config/autostart"
chmod +x "$DIR/mxring.sh"
cat > "$HOME/.config/autostart/mxring.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=MX Ring
Comment=Action Ring with haptic feedback for Logitech MX Master 4
Exec="$DIR/mxring.sh"
Icon=input-mouse
X-GNOME-Autostart-enabled=true
NoDisplay=false
DESKTOP
echo "   $HOME/.config/autostart/mxring.desktop"

echo "Done. Start now without re-login:  setsid \"$DIR/mxring.sh\" &"
