#!/bin/bash
# For the installed Matrix Studio version on the Zero W.
set -euo pipefail
cd "$(dirname "$0")"
app=/opt/matrix-display
unit=/etc/systemd/system/matrix-bears.service
test -e "$app/player.py"
test ! -e "$unit"
test ! -e "$app/bears.py"
id matrix-studio >/dev/null
stage=$(mktemp -d)
trap 'rm -f "$stage"/{program.py,views.py,app.js}; rmdir "$stage"' EXIT
python3 -B integrate.py "$app" "$stage"
PYTHONPATH="$stage:$app" python3 -B -c 'from program import read; from views import render; import bears; assert any(r["id"]=="bears" for r in read()["rows"]), "Playlist full"; print("Preflight passed")'
sudo -v
backup=$(sudo mktemp -d /opt/before-bears.XXXXXX)
echo "Backup: $backup"
sudo cp -p "$app/program.py" "$app/views.py" "$app/web/app.js" "$backup/"
running=no
if systemctl is-active --quiet matrix-display; then running=yes; fi
rollback() {
    trap - ERR
    echo "Rolling back to $backup"
    sudo systemctl disable --now matrix-bears || true
    sudo install -m 644 "$backup"/{program.py,views.py} "$app/"
    sudo install -m 644 "$backup/app.js" "$app/web/"
    sudo rm -f "$app/bears.py" "$unit"
    sudo systemctl daemon-reload
    sudo systemctl restart matrix-studio
    if [ "$running" = yes ]; then sudo systemctl restart matrix-display; fi
    exit 1
}
trap rollback ERR
sudo install -m 644 bears.py "$stage"/{program.py,views.py} "$app/"
sudo install -m 644 "$stage/app.js" "$app/web/"
sudo install -m 644 matrix-bears.service "$unit"
sudo systemctl daemon-reload
sudo systemctl enable --now matrix-bears
sudo systemctl restart matrix-studio
if [ "$running" = yes ]; then sudo systemctl restart matrix-display; fi
sleep 15
systemctl is-active --quiet matrix-studio
systemctl is-active --quiet matrix-bears
if [ "$running" = yes ]; then systemctl is-active --quiet matrix-display; fi
echo "Reload Studio, enable Chicago Bears, then Apply changes."
