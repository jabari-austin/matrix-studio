"""Run on a PC or Pi with Python 3.11+ and Pillow. No GPIO or internet needed."""
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

import display
from layouts import LAYOUTS, render
from settings import brightness


def sample(now):
    days = [(now + timedelta(days=i)).date().isoformat() for i in range(3)]
    return {
        'current': dict(temperature_2m=42, relative_humidity_2m=57, weather_code=3, is_day=0),
        'daily': dict(time=days, sunrise=[d+'T07:20' for d in days],
                      sunset=[d+'T16:45' for d in days], temperature_2m_max=[48, 51, 55],
                      temperature_2m_min=[32, 41, 38], precipitation_probability_max=[5, 70, 100]),
        'stale': False
    }


class PanelTests(unittest.TestCase):
    def test_overnight(self):
        for hour, minute, expected in [(21,59,20), (22,0,5), (0,0,5), (6,59,5), (7,0,20)]:
            self.assertEqual(brightness(datetime(2026, 12, 18, hour, minute)), expected)

    def test_all_layouts(self):
        for now in (datetime(2028, 2, 29, 0, 0), datetime(2026, 12, 31, 23, 59)):
            data = sample(now)
            for name in LAYOUTS:
                for feed in (data, dict(data, stale=True), None):
                    image = render(name, now, feed, LAYOUTS)
                    self.assertEqual(image.size, (32, 64))
                    self.assertIsNotNone(image.crop((0, 0, 32, 62)).getbbox())

    def test_rotation_and_cycle(self):
        # Run well past the first analog-to-digital transition.
        order = list(display.CONFIG['playlist'])
        seen = []

        def record(name, now, data, playlist):
            seen.append(name)
            return render(name, now, data, playlist)

        class Panel:
            count = 0

            def CreateFrameCanvas(self):
                return self

            def SetImage(self, frame, unsafe=False):
                self.size = frame.size

            def SwapOnVSync(self, canvas):
                self.count += 1
                if self.count == 100 * len(order) + 1:
                    raise KeyboardInterrupt
                return self

        panel = Panel()
        with patch('display.datetime') as simulated, patch('display.render', side_effect=record), patch('display.load_weather', return_value=sample(datetime.now())), \
             patch('display.time.sleep'), patch('display.time.monotonic', side_effect=range(10000)):
            simulated.now.return_value = datetime.now()
            with self.assertRaises(KeyboardInterrupt):
                display.play(panel)
        self.assertEqual(seen, order * 100 + [order[0]])
        self.assertEqual(panel.size, (64, 32))


if __name__ == '__main__':
    unittest.main()
