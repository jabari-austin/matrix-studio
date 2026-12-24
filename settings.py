"""Shared configuration and local-time brightness rules."""
import tomllib
from datetime import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CACHE = Path('/var/cache/matrix-weather/forecast.json')
with (ROOT / 'settings.toml').open('rb') as source:
    CONFIG = tomllib.load(source)


def brightness(now, panel=CONFIG['panel']):
    start = time.fromisoformat(panel['dim_at'])
    end = time.fromisoformat(panel['brighten_at'])
    current = now.time()
    if start > end:
        dim = current >= start or current < end
    else:
        dim = start <= current < end
    value = panel['night_percent' if dim else 'day_percent']
    if not 1 <= value <= 100:
        raise ValueError('Panel brightness must be between 1 and 100')
    return value
