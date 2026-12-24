"""Drive the Seengreat panel. Network access belongs to the weather timer."""
import signal
import time
from datetime import datetime

from PIL import Image
from layouts import LAYOUTS, ONLINE, render
from settings import CONFIG, brightness
from weather import load_weather


def open_panel():
    from rgbmatrix import RGBMatrix, RGBMatrixOptions

    options = RGBMatrixOptions()
    options.rows = 32
    options.cols = 64
    options.hardware_mapping = 'regular'
    options.gpio_slowdown = CONFIG['panel']['gpio_slowdown']
    options.limit_refresh_rate_hz = CONFIG['panel']['refresh_hz']
    options.pwm_bits = 7
    options.pwm_lsb_nanoseconds = 130
    options.brightness = brightness(datetime.now())
    options.drop_privileges = True
    return RGBMatrix(options=options)


def play(matrix):
    playlist = CONFIG['playlist']
    if not playlist or any(name not in LAYOUTS or seconds < 1
                           for name, seconds in playlist.items()):
        raise ValueError('Check playlist names and durations in settings.toml')
    canvas = matrix.CreateFrameCanvas()
    cycles = 0
    last_brightness = None
    while True:
        for name, seconds in playlist.items():
            data = load_weather() if name in ONLINE else None
            end = time.monotonic() + seconds
            previous = None
            while time.monotonic() < end:
                now = datetime.now()
                level = brightness(now)
                if last_brightness != level:
                    matrix.brightness = level
                    last_brightness = level
                    print('Brightness', level, flush=True)
                # Static pages only need a redraw on entry or a brightness change.
                key = (level, now.second if name in ('analog', 'clock') else None)
                if key != previous:
                    frame = render(name, now, data, playlist)
                    # The panel's native TOP arrow points right.
                    rotated = frame.transpose(Image.Transpose.ROTATE_90)
                    canvas.SetImage(rotated, unsafe=False)
                    canvas = matrix.SwapOnVSync(canvas)
                    if cycles < 4 and previous is None:
                        print('Cycle', cycles + 1, 'displayed', name, flush=True)
                    previous = key
                time.sleep(0.15)
        cycles += 1


def stop(signum, frame):
    raise KeyboardInterrupt


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, stop)
    panel = open_panel()
    try:
        play(panel)
    except KeyboardInterrupt:
        pass
    finally:
        panel.Clear()
