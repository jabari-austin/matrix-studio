#!/bin/bash
# For the installed Matrix Studio version on the Zero W.
set -euo pipefail
cd "$(dirname "$0")"
app=/opt/matrix-display
unit=/etc/systemd/system/matrix-printer.service
test -e "$app/player.py"
test ! -e "$unit"
test ! -e "$app/printer.py"
id matrix-studio >/dev/null
python3 -c "import websocket" || { echo "First run: sudo apt install python3-websocket"; exit 1; }
stage=$(mktemp -d)
trap 'rm -f "$stage"/{program.py,views.py,player.py,app.js}; rmdir "$stage"' EXIT
python3 -B integrate.py "$app" "$stage"
PYTHONPATH="$stage:$app" python3 -B -c 'from program import read; from views import render; import printer; assert any(r["id"]=="printer" for r in read()["rows"]), "Playlist full"; print("Preflight passed")'
sudo -v
backup=$(sudo mktemp -d /opt/before-printer.XXXXXX)
echo "Backup: $backup"
sudo cp -p "$app/program.py" "$app/views.py" "$app/player.py" "$app/web/app.js" "$backup/"
running=no
if systemctl is-active --quiet matrix-display; then running=yes; fi
rollback() {
    trap - ERR
    echo "Rolling back to $backup"
    sudo systemctl disable --now matrix-printer || true
    sudo install -m 644 "$backup"/{program.py,views.py,player.py} "$app/"
    sudo install -m 644 "$backup/app.js" "$app/web/"
    sudo rm -f "$app/printer.py" "$unit"
    sudo systemctl daemon-reload
    sudo systemctl restart matrix-studio
    if [ "$running" = yes ]; then sudo systemctl restart matrix-display; fi
    exit 1
}
trap rollback ERR
sudo install -m 644 printer.py "$stage"/{program.py,views.py,player.py} "$app/"
sudo install -m 644 "$stage/app.js" "$app/web/"
sudo install -m 644 matrix-printer.service "$unit"
sudo systemctl daemon-reload
sudo systemctl enable --now matrix-printer
sudo systemctl restart matrix-studio
if [ "$running" = yes ]; then sudo systemctl restart matrix-display; fi
sleep 15
systemctl is-active --quiet matrix-studio
systemctl is-active --quiet matrix-printer
if [ "$running" = yes ]; then systemctl is-active --quiet matrix-display; fi
echo "Reload Studio, enable 3D printer, then Apply changes."
