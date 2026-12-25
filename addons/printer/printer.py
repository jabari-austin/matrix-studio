"""Elegoo Centauri Carbon screen for Matrix Studio. The player only reads local JSON.

Read-only: the one command ever sent to the printer is "report status".
Check the connection with: python3 printer.py check
"""
import json
import os
import sys
import time
import uuid
from pathlib import Path

CACHE = Path(os.environ.get("PRINTER_CACHE", "/run/matrix-printer/status.json"))
IP = os.environ.get("PRINTER_IP", "10.0.0.149")
STALE = 60            # seconds without a status before showing OFFLINE
LOST = 30 * 60        # stop showing OFFLINE after this long
FINISHED = 30 * 60    # keep DONE or STOPPED on the panel this long


def summarize(status):
    """Reduce the printer's status message to what the panel needs."""
    info = status.get("PrintInfo") or {}
    current = status.get("CurrentStatus", 0)
    current = current if isinstance(current, list) else [current]
    phase, fault = info.get("Status", 0), info.get("ErrorNumber") or 0
    ticks, total = float(info.get("CurrentTicks") or 0), float(info.get("TotalTicks") or 0)
    done = info.get("Progress")
    if done is None:
        done = 100 * ticks / total if total else 0
    if fault:
        state = "error"
    elif phase in (5, 6):
        state = "paused"
    elif 1 in current:
        state = "printing"
    elif phase == 9:
        state = "done"
    elif phase in (7, 8):
        state = "stopped"
    else:
        state = "idle"
    return dict(state=state, fault=fault, percent=max(0, min(100, int(float(done)))),
                left=int(max(0, total-ticks)//60) if total else None)


def statuses():
    """Yield every raw status the printer sends."""
    import websocket
    link = websocket.create_connection(f"ws://{IP}:3030/websocket", timeout=10,
                                       suppress_origin=True)
    board, asked, heard = "", -1e9, time.monotonic()
    try:
        while True:
            tick = time.monotonic()
            if tick - heard > STALE:
                raise ConnectionError("connected, but no status arrived")
            if tick - asked > 5:
                link.send(json.dumps({"Id":uuid.uuid4().hex, "Data":{
                    "Cmd":0, "Data":{}, "RequestID":uuid.uuid4().hex, "MainboardID":board,
                    "TimeStamp":int(time.time()), "From":1}, "Topic":"sdcp/request/"+board}))
                asked = tick
            try:
                raw = link.recv()
            except websocket.WebSocketTimeoutException:
                continue
            if not raw:
                raise ConnectionError("printer closed the connection")
            try:
                message = json.loads(raw)
            except ValueError:
                continue
            if not isinstance(message, dict):
                continue
            board = message.get("MainboardID") or board
            for box in (message, message.get("Data")):
                if isinstance(box, dict) and isinstance(box.get("Status"), dict):
                    heard = time.monotonic()
                    yield box["Status"]
    finally:
        link.close()


def update():
    """One lightweight background worker. Never wait on the network in render()."""
    backoff, written, ended = 15, -1e9, None
    previous = None
    while True:
        try:
            for status in statuses():
                backoff = 15
                job = summarize(status)
                if job["state"] in ("done","stopped"):
                    ended = ended or time.time()
                    if time.time()-ended > FINISHED:
                        job["state"] = "idle"
                else:
                    ended = None
                if job == previous and time.monotonic()-written < 10:
                    continue
                temp = CACHE.with_suffix(".tmp")
                temp.write_text(json.dumps(dict(job=job, fetched=time.time())))
                temp.replace(CACHE)
                previous, written = job, time.monotonic()
        except Exception as exc:
            print("Printer update failed:", exc, flush=True)
        time.sleep(backoff)
        backoff = min(120, backoff*2)


def cached():
    """Return (job, age in seconds), or (None, 0) without a usable cache."""
    try:
        record = json.loads(CACHE.read_text())
        return record["job"], max(0, time.time()-record["fetched"])
    except (OSError, ValueError, KeyError, TypeError):
        return None, 0


_shown = [-1e9, False]


def showing():
    """False when the printer has nothing to say, so the player can skip it."""
    if time.monotonic()-_shown[0] > 5:
        job, age = cached()
        busy = bool(job) and job["state"] != "idle"
        if busy and age > STALE:        # lost contact: only matters during a job
            busy = job["state"] not in ("done","stopped") and age < LOST
        _shown[:] = time.monotonic(), busy
    return _shown[1]


def draw(image, job, age=0):
    from PIL import ImageDraw
    from pixels import AMBER, CYAN, GREEN, LINE, MUTED, PINK, WHITE, pixel_text, pixel_width
    d = ImageDraw.Draw(image)
    w,h = image.size

    def text(y,s,color=WHITE,scale=1):
        pixel_text(d,((w-pixel_width(s,scale))//2,y),s,color,scale)

    if not job or age > STALE or job["state"] == "idle":
        offline = not job or age > STALE
        text(h//2-9,"PRINTER",CYAN)
        text(h//2+2,"OFFLINE" if offline else "IDLE",AMBER if offline else MUTED)
        return
    state,left = job["state"],job["left"]
    color = dict(error=PINK,paused=AMBER,stopped=AMBER,done=CYAN).get(state,GREEN)
    if state == "printing":
        line = "PRINTING" if left is None else f"{left//60}H {left%60}M" if left >= 60 else f"{left}M"
    else:
        line = f"ERR {job['fault']}" if state == "error" else state
    percent = 100 if state == "done" else job["percent"]
    top,middle,bar = (17,34,46) if w == 32 else (3,16,24)
    if w == 32:
        text(4,"PRINT",MUTED)
    text(top,f"{percent}%",color,2)
    text(middle,line,WHITE if state == "printing" else color)
    d.rectangle((2,bar,w-3,bar+3),fill=LINE)
    if percent:
        d.rectangle((2,bar,1+max(1,(w-4)*percent//100),bar+3),fill=color)


def render_printer(image):
    draw(image,*cached())


def check():
    print(f"Connecting to ws://{IP}:3030/websocket", flush=True)
    try:
        status = next(statuses())
    except Exception as exc:
        raise SystemExit(f"FAILED: {exc}")
    print(json.dumps(status,indent=2))
    print("OK:",summarize(status))


if __name__ == "__main__":
    check() if sys.argv[1:] == ["check"] else update()
