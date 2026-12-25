# Matrix Studio

A Raspberry Pi Zero W drives a 64×32 HUB75 LED panel through a Seengreat RGB
Matrix HAT. You arrange the screens from a phone or PC on the same Wi-Fi.

<img src="docs/startup.gif" width="140" alt="The startup cube animation on the panel">

- Built-in screens: digital, analog and binary clocks, weather, forecast,
  rain chance, month, week, day of year, sunrise and sunset, moon phase and
  Pi health.
- Your own cards, countdowns, scrolling text and pixel art.
- Works in all four orientations, with a day and night brightness schedule.
- Optional [Chicago Bears scoreboard](addons/bears/README.md).

## Hardware

- Raspberry Pi Zero W (the original, ARMv6)
- Seengreat RGB Matrix HAT
- One 64×32 HUB75 panel

Never plug or unplug the panel while it is powered.

## Install on a fresh card

The bundled driver was compiled for one setup, so these need to match:

- Raspberry Pi OS **32-bit**
- Python 3.13
- A user named `matrix`

Connect over SSH as `matrix`, then run:

```sh
sudo apt-get update
sudo apt install -y git python3-pil
git clone https://github.com/jabari-austin/matrix-studio matrix-studio
cd matrix-studio
bash restore.sh
```

`restore.sh` checks the setup, runs the tests, and refuses to overwrite an
existing installation. The dashboard starts by itself. The panel stays off
until you start it:

```sh
sudo systemctl start matrix-weather.timer matrix-display
systemctl status matrix-display matrix-studio --no-pager
```

Once it is stable, start it on every boot with
`sudo systemctl enable matrix-weather.timer matrix-display`.

## Use the dashboard

Open `http://<your-pi-address>:8080/` on the same trusted Wi-Fi. Read the
access key on the Pi with `sudo cat /etc/matrix-studio.key`. Each install makes
its own key, and it is never stored in this repository.

The connection is not encrypted. Keep the dashboard off the public internet.

## Settings

`settings.toml` holds the brightness, weather location, time zone and first
playlist. The location ships as Baltimore. If you change it, also change the
word "Baltimore" in `web/app.js`, and set the Pi's own time zone to match.

Changes made in the dashboard are saved in `/var/lib/matrix-studio/` on the Pi
and take priority over `settings.toml`. They are not part of this repository,
so back them up before you replace the card:

```sh
sudo tar -C /var/lib/matrix-studio -czf ~/studio-data.tgz .
```

## How it fits together

| Part | What it does |
|---|---|
| `player.py`, `display.py` | Draw to the panel (`matrix-display.service`) |
| `server.py`, `web/` | The dashboard (`matrix-studio.service`) |
| `program.py` | Playlist rules shared by both |
| `views.py`, `layouts.py`, `pixels.py` | The screens, font and icons |
| `weather.py` | Refreshes the forecast every 15 minutes (`matrix-weather.timer`) |
| `orientation.py` | Optional tilt sensor, off by default (`matrix-imu.service`) |
| `build_cube.py`, `cube.rgbz` | The startup animation |
| `rgbmatrix/` | Compiled panel driver |

The startup cube plays once each time the display service starts. For 2×2
tiles, run `sudo python3 /opt/matrix-display/build_cube.py 2`, then
`sudo systemctl restart matrix-display`. Use `3` to switch back.

## Tests

These run on a PC or the Pi with Python 3.11 or later and Pillow. They need no
panel or internet.

```sh
python3 -B -m unittest test_studio test_display
```

## Credits

- Panel driver: [hzeller/rpi-rgb-led-matrix](https://github.com/hzeller/rpi-rgb-led-matrix/tree/6d137a4abea24dbb543844462862b508938670f7),
  under the GNU GPL version 2. The license is in `rgbmatrix/COPYING`. The files
  in `rgbmatrix/` were built from that commit with
  `make -j1 -C lib LTO_FLAGS= 'DEFINES+=-DDISABLE_BUSY_WAITING'`, and the Python
  extensions with Cython 3 for Python 3.13.
- Weather data by [Open-Meteo](https://open-meteo.com/),
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Values are rounded.
- The scoreboard reads ESPN's unofficial public feed. This project is not
  affiliated with ESPN, the NFL or the Chicago Bears.
