"""The dashboard writes data only. Display and preview share these rules."""
import json
import os
import re
import time
from datetime import date, datetime
from pathlib import Path

from settings import CONFIG, brightness

STATE = Path(os.getenv("MATRIX_STATE", "/var/lib/matrix-studio"))
RUN = Path(os.getenv("MATRIX_RUN", "/run/matrix-display"))
FILE = STATE / "program.json"
TITLES = {
    "clock": "Digital clock", "weather": "Weather", "forecast": "Forecast",
    "month": "Month", "week": "Week", "day_of_year": "Day of year",
    "sunlight": "Sunrise & sunset", "analog": "Analog clock", "binary": "Binary clock",
    "health": "Pi health", "rain": "Rain chance", "moon": "Moon phase",
}
TEMPLATES = {"card", "countdown", "ticker", "art"}
ANGLES = ("right", "down", "left", "up")


def defaults():
    order = CONFIG["playlist"]
    rows = [dict(id=name, kind=name, name=TITLES[name], seconds=order.get(name, 5),
                 enabled=name in order) for name in dict.fromkeys([*order, *TITLES])]
    return dict(revision=0, angle="right", auto=False, hold="", blank=False,
                panel=dict(CONFIG["panel"]), rows=rows)


def atomic(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, separators=(",", ":")), encoding="utf8")
    tmp.replace(path)


def check(test, message):
    if not test:
        raise ValueError(message)


def validate(p):
    check(isinstance(p, dict) and isinstance(p["rows"], list), "Invalid program")
    check(type(p["revision"]) is int and p["revision"] >= 0, "Invalid revision")
    check(isinstance(p["hold"], str), "Invalid pin")
    check(p["angle"] in ANGLES, "Choose a valid orientation")
    check(all(type(p[k]) is bool for k in ("auto", "blank")), "Invalid mode")
    panel = p["panel"]
    for k in ("dim_at", "brighten_at"):
        datetime.strptime(panel[k], "%H:%M")
        check(len(panel[k]) == 5, "Use HH:MM")
        datetime.fromisoformat("2000-01-01T" + panel[k])
    for k in ("day_percent", "night_percent"):
        check(type(panel[k]) is int and 1 <= panel[k] <= 100, "Brightness must be 1–100")
    rows = p["rows"]
    check(1 <= len(rows) <= 32, "Keep 1–32 screens")
    ids, enabled = set(), set()
    for row in rows:
        key = row["id"]
        kind = row["kind"]
        check(re.fullmatch("[a-z0-9_]{1,40}", key) and key not in ids, "Invalid screen ID")
        ids.add(key)
        check(kind in TEMPLATES or (kind in TITLES and kind == key), "Unknown layout")
        check(type(row["enabled"]) is bool, "Invalid switch")
        if row["enabled"]:
            enabled.add(key)
        check(isinstance(row["name"], str) and 1 <= len(row["name"].strip()) <= 32, "Name required")
        check(type(row["seconds"]) is int and 1 <= row["seconds"] <= 3600, "Use 1–3600 whole seconds")
        if kind in TEMPLATES:
            for k in ("color", "bg"):
                check(re.fullmatch("#[0-9a-fA-F]{6}", row[k]), "Invalid color")
            for k in ("text", "caption"):
                check(isinstance(row[k], str) and len(row[k]) <= 90, "Text too long")
            check(kind == "ticker" or len(row["text"]) <= 8, "Use eight characters")
            check(len(row["caption"]) <= 8, "Use eight characters")
            if kind == "countdown":
                date.fromisoformat(row["date"])
            if kind == "art":
                for k, asset in row["images"].items():
                    check(k in ("wide", "tall") and re.fullmatch("[0-9a-f]{32}", asset),
                          "Invalid image reference")
                    check((STATE / (asset+".png")).is_file(), "Missing artwork")
                check(row["images"], "Choose an image")
    check(enabled, "Enable at least one screen")
    check(not p["hold"] or p["hold"] in enabled, "Enable the pinned screen or resume rotation")
    return p


def read():
    return validate(json.loads(FILE.read_text(encoding="utf8"))) if FILE.exists() else defaults()


def temperature():
    try:
        return round(float(Path("/sys/class/thermal/thermal_zone0/temp").read_text()) / 1000, 1)
    except (OSError, ValueError):
        return None


def uptime():
    try:
        return int(float(Path("/proc/uptime").read_text().split()[0]))
    except (OSError, ValueError):
        return 0


def live():
    try:
        status = json.loads((RUN / "preview/live.json").read_text())
        if abs(time.time() - status["time"]) < 6:
            return status
    except (OSError, ValueError, KeyError):
        pass
    return None
