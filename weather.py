"""Fetch Open-Meteo separately from the GPIO process. Keep the last good result."""
import json
import time
from datetime import datetime
from urllib.parse import urlencode
from urllib.request import urlopen

from settings import CACHE, CONFIG

ENDPOINT = 'https://api.open-meteo.com/v1/forecast'
CURRENT = ('temperature_2m', 'relative_humidity_2m', 'weather_code', 'is_day')
DAILY = ('temperature_2m_max', 'temperature_2m_min',
         'precipitation_probability_max', 'sunrise', 'sunset')


def fetch():
    params = dict(CONFIG['weather'], temperature_unit='fahrenheit',
                  current=','.join(CURRENT), daily=','.join(DAILY), forecast_days=3)
    with urlopen(ENDPOINT + '?' + urlencode(params, safe=','), timeout=25) as response:
        result = json.load(response)
    current = result['current']
    daily = result['daily']
    for key in CURRENT:
        round(current[key])
    for i in range(3):
        datetime.fromisoformat(daily['time'][i])
        for key in DAILY[:3]:
            round(daily[key][i])
        for key in ('sunrise', 'sunset'):
            datetime.fromisoformat(daily[key][i])
    return dict(current=current, daily=daily, fetched=time.time())


def load_weather(path=CACHE):
    try:
        data = json.loads(path.read_text())
        age = time.time() - data['fetched']
        if not 0 <= age <= 6 * 3600:
            return None
        data['stale'] = age > 1800
        return data
    except (OSError, ValueError, TypeError, KeyError):
        return None


if __name__ == '__main__':
    data = fetch()
    temporary = CACHE.with_suffix('.tmp')
    temporary.write_text(json.dumps(data))
    temporary.replace(CACHE)
    print('Updated Open-Meteo at', data['current']['time'])
