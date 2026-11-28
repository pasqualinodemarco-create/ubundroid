#!/bin/sh
set -eu
cd "$(dirname "$0")"
# La versione si modifica solo in ubundroid.py (costante VERSION).
version=$(sed -n "s/^VERSION = '\(.*\)'$/\1/p" ubundroid.py)
[ -n "$version" ] || { echo 'VERSION non trovata in ubundroid.py' >&2; exit 1; }
debversion=$(printf '%s' "$version" | sed 's/-/~/')
root=build/ubundroid
rm -rf "$root"
mkdir -p "$root/DEBIAN" "$root/usr/bin" "$root/usr/share/ubundroid" "$root/usr/share/applications" "$root/usr/share/doc/ubundroid" "$root/usr/share/icons/hicolor/scalable/apps"
cp ubundroid.svg "$root/usr/share/icons/hicolor/scalable/apps/ubundroid.svg"
mkdir -p "$root/usr/share/ubundroid/icons"
cp icons/ubundroid-512.png "$root/usr/share/ubundroid/icons/"
for size in 16 24 32 48 64 128 256 512; do
    mkdir -p "$root/usr/share/icons/hicolor/${size}x${size}/apps"
    cp "icons/ubundroid-${size}.png" "$root/usr/share/icons/hicolor/${size}x${size}/apps/ubundroid.png"
done
cp ubundroid.py "$root/usr/share/ubundroid/"
cp README.md LICENSE "$root/usr/share/doc/ubundroid/"
printf '%s\n' '#!/bin/sh' 'exec /usr/bin/python3 /usr/share/ubundroid/ubundroid.py "$@"' > "$root/usr/bin/ubundroid"
chmod 755 "$root/usr/bin/ubundroid"
cat > "$root/DEBIAN/control" <<EOT
Package: ubundroid
Version: $debversion
Section: utils
Priority: optional
Architecture: all
Maintainer: Pasqualino De Marco <pasqualinodemarco-create@users.noreply.github.com>
Depends: python3 (>= 3.10), python3-tk, python3-pil, python3-pil.imagetk, adb, blueman, bluez, bluez-obexd, xdg-utils, python3-gi, gir1.2-gstreamer-1.0, gir1.2-gst-plugins-base-1.0, gstreamer1.0-plugins-base, gstreamer1.0-plugins-good, gstreamer1.0-libav, gstreamer1.0-x
Suggests: scrcpy, android-sdk-platform-tools-common
Conflicts: android-bridge, udroid
Replaces: android-bridge, udroid
Provides: android-bridge, udroid
Description: Interfaccia desktop italiana per smartphone Android
 USB e Wi-Fi tramite ADB, file e informazioni del telefono,
 controllo schermo con scrcpy opzionale e Bluetooth tramite Blueman.
EOT
cat > "$root/usr/share/applications/ubundroid.desktop" <<'EOT'
[Desktop Entry]
Type=Application
Name=UBUNDROID
Comment=Collega il tuo smartphone Android
Exec=ubundroid
Icon=ubundroid
Terminal=false
Categories=Utility;System;
Keywords=android;adb;scrcpy;bluetooth;telefono;smartphone;
StartupNotify=true
StartupWMClass=UBUNDROID
EOT
dpkg-deb --root-owner-group --build "$root" "../ubundroid_${version}_all.deb"
