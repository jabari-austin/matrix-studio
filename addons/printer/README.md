# 3D printer for Matrix Studio

Shows progress, time left and faults from an Elegoo Centauri Carbon on the same
network. Read-only: it never controls the printer. Tested in simulation with and
without the bears add-on.

## Install

Set your printer's address in `matrix-printer.service`, then run as matrix:

    sudo apt install -y python3-websocket
    cd ~/matrix-studio/addons/printer
    PRINTER_IP=10.0.0.149 python3 printer.py check
    bash install.sh

Only install once `check` prints OK. The installer backs up the changed files in
`/opt/before-printer.XXXXXX` and restarts Studio, and the panel if it was on.

Refresh Studio, turn 3D printer on and Apply changes. The rotation skips it while
the printer is idle. DONE and STOPPED stay up for 30 minutes. Pin it to keep it on.

## How it works

`matrix-printer.service` listens on the printer's port 3030 and writes only to
`/run/matrix-printer/status.json` in RAM. The player and dashboard read that file.
OFFLINE means no status for 60 seconds. The panel redraws about every 15 seconds.

## Diagnostics

    systemctl status matrix-printer --no-pager
    journalctl -u matrix-printer -n 20 --no-pager
    cat /run/matrix-printer/status.json

To stop it, run `sudo systemctl disable --now matrix-printer`.
