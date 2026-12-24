#!/bin/bash
# Run as root from the staged source directory on the Zero W.
set -euo pipefail
dest=/opt/matrix-display
cd "$(dirname "$0")"
test "$EUID" = 0
test -d "$dest/rgbmatrix"
cmp layouts.py "$dest/layouts.py"
cmp settings.toml "$dest/settings.toml"
if ! id matrix-studio >/dev/null 2>&1; then
    useradd --system --no-create-home --home-dir /var/lib/matrix-studio --shell /usr/sbin/nologin matrix-studio
fi
if ! test -s /etc/matrix-studio.key; then
    (umask 077; python3 -c 'import secrets; print(secrets.token_urlsafe(18))' > /etc/matrix-studio.key)
fi
backup=$(mktemp -d /opt/matrix-before-studio.XXXXXX)
echo "Rollback folder $backup"
cp -a "$dest" "$backup/display"
if [ -f /etc/systemd/system/matrix-display.service ]; then
    cp -a /etc/systemd/system/matrix-display.service "$backup/"
fi
install -d "$dest/web"
install -m 644 web/{index.html,style.css,app.js,cube.svg,favicon.ico,favicon.svg,manifest.webmanifest,matrix-led.svg,matrix-180.png,matrix-192.png,matrix-512.png} "$dest/web/"
install -m 644 server.py program.py views.py orientation.py player.py test_studio.py build_cube.py cube.rgbz "$dest/"
install -m 644 matrix-studio.service matrix-imu.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now matrix-studio
for n in $(seq 1 30); do
    if curl -fs --max-time 3 http://127.0.0.1:8080/ >/dev/null; then break; fi
    sleep 2
done
systemctl is-active matrix-studio
curl -fsS --max-time 15 http://127.0.0.1:8080/ >/dev/null
was_running=no
if systemctl is-active --quiet matrix-display; then was_running=yes; fi
install -m 644 matrix-display.service /etc/systemd/system/
systemctl daemon-reload
if [ "$was_running" = yes ]; then
    systemctl restart matrix-display
    for n in $(seq 1 25); do
        if test -s /run/matrix-display/preview/live.json; then break; fi
        sleep 2
    done
    if ! systemctl is-active --quiet matrix-display || ! test -s /run/matrix-display/preview/live.json; then
        journalctl -u matrix-display -n 12 --no-pager -o cat
        install -m 644 "$backup/matrix-display.service" /etc/systemd/system/
        systemctl daemon-reload
        systemctl restart matrix-display
        echo "Restored previous display service"
        exit 1
    fi
fi
systemctl is-enabled matrix-display matrix-weather.timer || true
systemctl is-active matrix-studio
vcgencmd get_throttled

