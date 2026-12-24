"""Portrait layouts. Draw on a 32 by 64 canvas, keeping row 63 for navigation."""
import calendar
import math
from datetime import datetime

from PIL import Image, ImageDraw

from pixels import (AMBER, CYAN, GREEN, LINE, MUTED, WHITE, builtin_icon,
                    pixel_text, pixel_width, week_dates)


class Page:
    def __init__(self):
        self.image = Image.new('RGB', (32, 64))
        self.draw = ImageDraw.Draw(self.image)

    def label(self, y, text, color=WHITE, scale=1):
        while scale > 1 and pixel_width(text, scale) > 32:
            scale -= 1
        x = (32 - pixel_width(text, scale)) // 2
        pixel_text(self.draw, (x, y), text, color, scale)


def clock(page, now, data):
    page.label(1, now.strftime('%a %d'), CYAN)
    page.label(9, now.strftime('%I'), WHITE, 4)
    page.label(32, now.strftime('%M'), AMBER, 4)
    page.label(55, now.strftime('%p %S'), GREEN)


def condition(code, daytime):
    if code < 2:
        return 'Sunny' if daytime else 'Clear night'
    if code < 4:
        return 'Cloudy'
    if code in (45, 48):
        return 'Fog'
    if code >= 95:
        return 'Storm'
    if 71 <= code <= 77 or code in (85, 86):
        return 'Snow'
    return 'Rain'


def weather(page, now, data):
    obs = data['current']
    name = condition(obs['weather_code'], obs['is_day'])
    page.label(1, now.strftime('%I:%M'))
    icon = Image.new('RGB', (64, 32))
    builtin_icon(ImageDraw.Draw(icon), name)
    page.image.paste(icon.crop((36, 0, 63, 29)), (2, 6))
    page.label(34, f"{obs['temperature_2m']:.0f}°F", GREEN, 2)
    page.label(47, f"{obs['relative_humidity_2m']:.0f}% RH", CYAN)
    page.label(55, 'NIGHT' if name == 'Clear night' else name, MUTED)


def month(page, now, data):
    page.label(1, now.strftime('%b'), CYAN, 2)
    page.label(14, now.strftime('%Y'))
    page.label(22, 'SMTWTFS', MUTED)
    weeks = calendar.Calendar(6).monthdayscalendar(now.year, now.month)
    for row, days in enumerate(weeks):
        for column, day in enumerate(days):
            if not day:
                continue
            x, y = 3 + 4 * column, 30 + 5 * row
            if day == now.day:
                page.draw.rectangle((x-1, y-1, x+1, y+1), fill=AMBER)
            else:
                page.draw.point((x, y), fill=MUTED if day < now.day else WHITE)


def week(page, now, data):
    page.label(0, now.strftime('%b %d'), CYAN)
    for row, day in enumerate(week_dates(now)):
        y = 8 + 8 * row
        today = day == now.date()
        if today:
            page.draw.rectangle((0, y-1, 31, y+5), fill=LINE)
        pixel_text(page.draw, (2, y), day.strftime('%a'), GREEN if today else MUTED)
        pixel_text(page.draw, (22, y), day.strftime('%d'), AMBER if today else WHITE)


def forecast(page, now, data):
    daily = data['daily']
    page.label(1, 'HI/LO °F', CYAN)
    start = daily['time'].index(now.date().isoformat())
    for row, index in enumerate(range(start, len(daily['time']))):
        day = datetime.fromisoformat(daily['time'][index])
        y = 10 + row * 18
        rain = daily['precipitation_probability_max'][index]
        high = daily['temperature_2m_max'][index]
        low = daily['temperature_2m_min'][index]
        pixel_text(page.draw, (0, y), day.strftime('%a'), GREEN if row == 0 else WHITE)
        chance = f'{rain:.0f}%'
        pixel_text(page.draw, (32 - pixel_width(chance), y), chance, CYAN)
        page.label(y+7, f'{high:.0f}/{low:.0f}', AMBER)
        if row < 2:
            page.draw.line((1, y+14, 30, y+14), fill=LINE)


def sunlight(page, now, data):
    daily = data['daily']
    index = daily['time'].index(now.date().isoformat())
    for key, y, color in [('sunrise', 0, AMBER), ('sunset', 31, CYAN)]:
        stamp = datetime.fromisoformat(daily[key][index])
        page.draw.pieslice((9, y+2, 21, y+14), 180, 360, fill=color)
        page.draw.line((4, y+9, 26, y+9), fill=MUTED)
        page.label(y+12, key, color)
        page.label(y+21, stamp.strftime('%I:%M %p'))


def analog(page, now, data):
    def point(turn, radius):
        angle = 2 * math.pi * turn
        return (round(15 + radius * math.sin(angle)),
                round(25 - radius * math.cos(angle)))

    page.label(1, now.strftime('%a %d'), CYAN)
    for tick in range(12):
        page.draw.point(point(tick / 12, 14), WHITE if tick % 3 == 0 else MUTED)
    page.draw.line([(15, 25), point((now.hour + now.minute / 60) / 12, 7)], fill=AMBER, width=2)
    page.draw.line([(15, 25), point(now.minute / 60, 11)], fill=WHITE)
    page.draw.point(point(now.second / 60, 12), fill=GREEN)
    page.label(45, now.strftime('%I:%M'))
    page.label(54, now.strftime('%p'), GREEN)

def day_of_year(page, now, data):
    day = now.timetuple().tm_yday

    page.label(4, "DAY", CYAN, 2)
    page.label(23, str(day), WHITE, 3)
    page.label(49, str(now.year), GREEN, 2)


LAYOUTS = {fn.__name__: fn for fn in (clock, weather, forecast, month, week, sunlight, analog, day_of_year)}
ONLINE = {'weather', 'sunlight', 'forecast'}


def render(name, now, data, playlist):
    page = Page()
    if name in ONLINE and (not data or now.date().isoformat() not in data['daily']['time']):
        page.label(15, 'WEATHER', CYAN)
        page.label(26, 'OFFLINE', AMBER)
        page.label(43, now.strftime('%I:%M'))
    else:
        LAYOUTS[name](page, now, data)
        if name in ONLINE and data['stale']:
            page.draw.rectangle((0, 0, 31, 6), fill='black')
            page.label(1, 'STALE', AMBER)
    start = (32 - 4 * len(playlist)) // 2
    for i, item in enumerate(playlist):
        x = start + 4 * i
        page.draw.line((x, 63, x+1, 63), fill=WHITE if item == name else LINE)
    return page.image
