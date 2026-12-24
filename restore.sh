#!/bin/bash
# Only for a fresh card with the same Zero W OS, architecture and Python ABI.
set -eu
cd "$(dirname "$0")"
dest=/opt/matrix-display
test "$(uname -m)" = armv6l
test "$(id -un)" = matrix
test ! -e "$dest"
for unit in *.service *.timer; do
    test ! -e "/etc/systemd/system/$unit"
done
python3 -EsB -c 'import sys, PIL, rgbmatrix; assert sys.version_info[:2] == (3, 13)'
python3 -EsB -m unittest test_display test_studio
sudo install -d "$dest" "$dest/rgbmatrix"
sudo install -m 644 *.py cube.rgbz audio.sh settings.toml README.md "$dest/"
sudo install -m 644 rgbmatrix/{__init__.py,core.so,graphics.so,librgbmatrix.so.1,COPYING} "$dest/rgbmatrix/"
sudo install -m 644 matrix-weather.service matrix-weather.timer /etc/systemd/system/
sudo bash install-studio.sh
sudo systemctl daemon-reload
sudo systemctl start matrix-weather.timer
echo 'Restored. Dashboard enabled. Display startup remains off. Read your new key with sudo cat /etc/matrix-studio.key'
