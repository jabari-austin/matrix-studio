"""Single display owner. Read validated data, never code, from Studio."""
import base64
import shutil
import time
import signal
import traceback
import zlib
from datetime import datetime
from pathlib import Path
from PIL import Image

from display import open_panel, stop
from program import FILE, RUN, defaults, atomic, read
from orientation import pose, rotation
from settings import brightness
from views import render, physical
from weather import load_weather


def startup(matrix, canvas):
    """Play once per service start, before the first playlist timer starts."""
    try:
        cfg = read()
        if cfg["blank"]:
            return
        angle = cfg["angle"]
        if cfg["auto"]:
            angle = rotation(cfg.get("calibration"), pose()) or angle
        matrix.brightness = brightness(datetime.now(), cfg["panel"])
        raw = zlib.decompress(Path(__file__).with_name("cube.rgbz").read_bytes())
        stride = 32 * 32 * 3
        if len(raw) != 96 * stride:
            raise ValueError("Expected 96 RGB frames")
        # Only light the central square. Skip late frames on a busy Zero W.
        started = time.monotonic()
        sent = 0
        index = 0
        while index < 96:
            index = max(index, int((time.monotonic() - started) * 24))
            if index >= 96:
                break
            tile = Image.frombytes("RGB", (32,32), raw[index*stride:(index+1)*stride])
            canvas.Clear()
            canvas.SetImage(physical(tile, angle), 16, 0, unsafe=False)
            canvas = matrix.SwapOnVSync(canvas)
            sent += 1
            index += 1
            time.sleep(max(0, started + index/24 - time.monotonic()))
        print(f"Startup cube sent {sent} frames in {time.monotonic()-started:.2f}s", flush=True)
    except Exception:
        # A missing or damaged animation must never prevent normal playback.
        traceback.print_exc()


def run(matrix):
    startup(matrix, matrix.CreateFrameCanvas())
    canvas = matrix.CreateFrameCanvas()
    current, previous, seen = None, None, -1
    config = defaults()
    since = check_at = heartbeat = weather_at = 0
    data = None
    angle = config["angle"]
    error = ""
    while True:
        tick = time.monotonic()
        now = datetime.now()
        if tick >= check_at:
            check_at = tick + 0.45
            stamp = FILE.stat().st_mtime_ns if FILE.exists() else 0
            if stamp != seen:
                try:
                    config = read()
                    angle = config["angle"]
                    error = ""
                except (KeyError, ValueError, OSError, TypeError) as exc:
                    error = str(exc)
                seen = stamp
            if config["auto"]:
                angle = rotation(config.get("calibration"), pose()) or angle
        if tick >= weather_at:
            data = load_weather()
            weather_at = tick + 15
        active = {r["id"]: r for r in config["rows"] if r["enabled"]}
        keys = list(active)
        if config["hold"]:
            if current != config["hold"]:
                current, since = config["hold"], tick
        elif current not in active:
            current, since = keys[0], tick
        elif tick - since >= active[current]["seconds"]:
            current, since = keys[(keys.index(current)+1) % len(keys)], tick

        row = active[current]
        elapsed = tick - since
        level = brightness(now, config["panel"])
        unit = int(elapsed * 8) if row["kind"] == "ticker" else (
            now.second if row["kind"] in ("analog","binary","clock") else now.minute)
        key = (current, since, config["revision"], angle, level, unit, weather_at)
        if key != previous:
            try:
                frame = render(row, now, data, angle, elapsed, keys)
                if config["blank"]:
                    frame.paste("black", (0, 0, *frame.size))
                fault = error
            except Exception as exc:
                traceback.print_exc()
                frame = Image.new("RGB", (32,64) if angle in ("right","left") else (64,32))
                fault = str(exc)
            if previous is None or previous[4] != level:
                matrix.brightness = level
            canvas.SetImage(physical(frame, angle), unsafe=False)
            canvas = matrix.SwapOnVSync(canvas)
            if previous is None or previous[0] != current:
                heartbeat = 0
            previous = key
        if tick >= heartbeat:
            heartbeat = tick + 1
            try:
                atomic(RUN / "preview/live.json", dict(time=time.time(), id=current, angle=angle,
                       level=level, error=fault, revision=config["revision"], width=frame.width,
                       pixels=base64.b64encode(frame.tobytes()).decode()))
            except OSError as exc:
                print("Preview unavailable", exc, flush=True)
                heartbeat = tick + 30
        time.sleep(0.11 if row["kind"] == "ticker" else 0.19)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, stop)
    # Prepare only the preview directory before the C++ driver drops privileges.
    preview = RUN / "preview"
    preview.mkdir(mode=0o755, exist_ok=True)
    shutil.chown(preview, user="daemon")
    panel = open_panel()
    try:
        run(panel)
    except KeyboardInterrupt:
        pass
    finally:
        panel.Clear()
