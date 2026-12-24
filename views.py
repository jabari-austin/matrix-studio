"""Shared screen renderer for the physical panel and browser preview."""
import math
from datetime import date, datetime
from functools import lru_cache

from PIL import Image, ImageDraw, ImageOps
from layouts import LAYOUTS, ONLINE, Page, condition
from pixels import AMBER, CYAN, GREEN, LINE, MUTED, WHITE, pixel_text, pixel_width, week_dates, builtin_icon
from program import STATE, temperature, uptime

WEATHER = ONLINE | {"rain"}


def label(draw, x, y, text, color=WHITE, scale=1, width=64):
    while scale > 1 and pixel_width(text, scale) > width:
        scale -= 1
    pixel_text(draw, (x - pixel_width(text, scale)//2, y), text, color, scale)


def landscape(image, kind, now, data):
    d = ImageDraw.Draw(image)
    if kind == "clock":
        label(d, 32, 1, now.strftime("%a %b %d"), CYAN)
        label(d, 32, 9, now.strftime("%I:%M"), WHITE, 3)
        label(d, 32, 25, now.strftime("%p %S"), AMBER)
    elif kind == "weather":
        obs = data["current"]
        icon = condition(obs["weather_code"], obs["is_day"])
        builtin_icon(d, icon)
        label(d, 18, 2, "NIGHT" if icon == "Clear night" else icon, CYAN)
        label(d, 18, 10, f"{obs['temperature_2m']:.0f}°F", GREEN, 2, 36)
        label(d, 18, 24, f"{obs['relative_humidity_2m']:.0f}% RH")
    elif kind == "forecast":
        daily = data["daily"]
        start = daily["time"].index(now.date().isoformat())
        label(d, 32, 0, "DAY HI/LO F RAIN", MUTED)
        for i in range(start, len(daily["time"])):
            y = 8 + 8*(i-start)
            stamp = date.fromisoformat(daily["time"][i])
            pixel_text(d, (0, y), stamp.strftime("%a"), GREEN if i == start else WHITE)
            label(d, 30, y, f"{daily['temperature_2m_max'][i]:.0f}/{daily['temperature_2m_min'][i]:.0f}", AMBER)
            label(d, 55, y, f"{daily['precipitation_probability_max'][i]:.0f}%", CYAN)
    elif kind == "week":
        for i, day in enumerate(week_dates(now)):
            x = 5 + 9*i
            if day == now.date():
                d.rectangle((x-4, 8, x+4, 28), fill=LINE)
            label(d, x, 10, day.strftime("%a")[0], CYAN)
            label(d, x, 20, day.strftime("%d"), AMBER if day == now.date() else WHITE)
        label(d, 32, 0, now.strftime("%b %d"))
    elif kind == "month":
        import calendar
        label(d, 15, 3, now.strftime("%b"), CYAN, 2)
        label(d, 15, 19, now.strftime("%Y"))
        pixel_text(d, (34, 1), "SMTWTFS", MUTED)
        for r, days in enumerate(calendar.Calendar(6).monthdayscalendar(now.year, now.month)):
            for c, day in enumerate(days):
                if day:
                    x, y = 35+4*c, 8+4*r
                    d.rectangle((x, y, x+1, y+1), fill=AMBER if day == now.day else MUTED)
    elif kind == "sunlight":
        daily = data["daily"]
        i = daily["time"].index(now.date().isoformat())
        for x, name, color in [(16, "sunrise", AMBER), (48, "sunset", CYAN)]:
            stamp = datetime.fromisoformat(daily[name][i])
            label(d, x, 2, name, color)
            label(d, x, 11, stamp.strftime("%I:%M"))
            label(d, x, 20, stamp.strftime("%p"), color)
    elif kind == "analog":
        face = Page()
        LAYOUTS["analog"](face, now, data)
        image.paste(face.image.crop((0, 10, 32, 41)))
        label(d, 48, 3, now.strftime("%a %d"), CYAN)
        label(d, 48, 13, now.strftime("%I:%M"))
        label(d, 48, 22, now.strftime("%p"), GREEN)
    elif kind == "day_of_year":
        label(d, 14, 4, "DAY", CYAN, 2)
        label(d, 14, 20, str(now.year), GREEN)
        label(d, 46, 8, str(now.timetuple().tm_yday), WHITE, 3, 35)


@lru_cache(maxsize=8)
def artwork(asset, size):
    with Image.open(STATE / (asset + ".png")) as raw:
        if raw.width > 64 or raw.height > 64:
            raise ValueError("Oversized image")
        return ImageOps.contain(raw.convert("RGB"), size, Image.Resampling.NEAREST)


def lines(image, entries):
    d = ImageDraw.Draw(image)
    step = (image.height-1) / len(entries)
    for i, (text, color, scale) in enumerate(entries):
        while scale > 1 and (pixel_width(text, scale) > image.width or scale*5 > step):
            scale -= 1
        y = int((i+0.5)*step - scale*2.5)
        label(d, image.width//2, y, text, color, scale, image.width)


def extra(image, row, now, data, elapsed):
    kind = row["kind"]
    w, h = image.size
    d = ImageDraw.Draw(image)
    x = w//2
    if kind == "health":
        temp = temperature()
        lines(image, [("PI ZERO", CYAN, 1), (f"{temp:.0f}°C" if temp is not None else "--", WHITE, 2),
                      (f"UP {uptime()//3600}H", GREEN, 1)])
    elif kind == "binary":
        y = h//2 - 9
        for j, (v, color) in enumerate([(now.hour, CYAN), (now.minute, AMBER), (now.second, GREEN)]):
            for i in range(6):
                a, b = x-14+5*i, y+j*6
                d.rectangle((a, b, a+2, b+2), fill=color if v & (32 >> i) else LINE)
        label(d, x, h-7, now.strftime("%H:%M:%S"))
    elif kind == "rain":
        daily = data["daily"]
        i = daily["time"].index(now.date().isoformat())
        chance = daily["precipitation_probability_max"][i]
        lines(image, [("RAIN", CYAN, 1), (f"{chance:.0f}%", WHITE, 3), ("TODAY", MUTED, 1)])
    elif kind == "moon":
        phase = ((now.date() - date(2000, 1, 6)).days / 29.53059) % 1
        cx, cy = (16, 22) if w == 32 else (15, 15)
        for dy in range(-12, 13):
            for dx in range(-12, 13):
                z = 144-dx*dx-dy*dy
                if z >= 0:
                    a = math.tau*phase
                    d.point((cx+dx, cy+dy), WHITE if dx*math.sin(a)-math.sqrt(z)*math.cos(a)>0 else LINE)
        x, y = (16, 41) if w == 32 else (48, 7)
        label(d, x, y, "MOON", CYAN)
        label(d, x, y+10, f"{50*(1-math.cos(math.tau*phase)):.0f}%", AMBER, 2, 32)
    elif kind == "art":
        files = row["images"]
        key = "tall" if w == 32 else "wide"
        art = artwork(files.get(key) or next(iter(files.values())), image.size)
        image.paste(art, ((w-art.width)//2, (h-art.height)//2))
    elif kind == "ticker":
        text = row["text"].upper()
        size = 2
        width = pixel_width(text, size)
        left = (w-width)//2 if width <= w else w-4 - int(elapsed*18) % (width+w)
        pixel_text(d, (left, h//2-5), text, row["color"], size)
    elif kind == "countdown":
        days = (date.fromisoformat(row["date"])-now.date()).days
        lines(image, [(row["text"], row["color"], 2), (str(abs(days)), WHITE, 3),
                      ("DAYS AGO" if days < 0 else "DAYS" if days else "TODAY", row["color"], 1)])
    else:
        entries = [(row["text"], row["color"], 3)]
        if row["caption"]:
            entries.append((row["caption"], WHITE, 2))
        lines(image, entries)


def render(row, now, data, angle, elapsed=0, active=()):
    kind = row["kind"]
    size = (32, 64) if angle in ("left", "right") else (64, 32)
    image = Image.new("RGB", size, row.get("bg", "#000000"))
    if kind in WEATHER and (not data or now.date().isoformat() not in data["daily"]["time"]):
        lines(image, [("WEATHER", CYAN, 1), ("OFFLINE", AMBER, 1), (now.strftime("%I:%M"), WHITE, 1)])
    elif kind in LAYOUTS:
        if size[0] == 32:
            page = Page()
            LAYOUTS[kind](page, now, data)
            image = page.image
        else:
            landscape(image, kind, now, data)
    else:
        extra(image, row, now, data, elapsed)
    d = ImageDraw.Draw(image)
    if kind in WEATHER and data and data.get("stale"):
        d.rectangle((0, 0, size[0]-1, 6), fill="black")
        label(d, size[0]//2, 1, "STALE", AMBER)
    if len(active) > 1 and kind != "art":
        step = min(4, size[0]//len(active))
        for i, key in enumerate(active):
            x = (size[0]-step*len(active))//2 + i*step
            y = size[1]-1
            d.line((x,y,x+int(step>2),y), fill=WHITE if row["id"] == key else LINE)
    return image


def physical(image, angle):
    return image.rotate({"up":0, "right":90, "down":180, "left":270}[angle], expand=True)
