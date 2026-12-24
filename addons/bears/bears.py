"""Chicago Bears scoreboard for Matrix Studio. The player only reads local JSON."""
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

CACHE = Path(os.environ.get("BEARS_CACHE", "/run/matrix-bears/game.json"))
BASE = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/"
ORANGE = (255, 92, 14)
WHITE = (238, 246, 255)
ICE = (99, 185, 255)
GOLD = (255, 190, 48)
GREEN = (72, 247, 155)


def score(team):
    value = team.get("score")
    if isinstance(value, dict):
        value = value.get("displayValue", value.get("value"))
    return str(int(float(value))) if value is not None else "-"


def games(payload):
    """Normalize ESPN's team schedule and weekly scoreboard formats."""
    for event in payload["events"]:
        comp = event["competitions"][0]
        sides = {t["homeAway"]: t for t in comp["competitors"]}
        away, home = sides["away"], sides["home"]
        names = [t["team"]["abbreviation"] for t in (away, home)]
        if "CHI" not in names:
            continue
        status = comp.get("status") or event["status"]
        info = status["type"]
        kick = datetime.fromisoformat(event["date"].replace("Z", "+00:00")).timestamp()
        state = info["state"]
        label = info["name"].removeprefix("STATUS_")
        period = status.get("period", 0)
        clock = status.get("displayClock", "")
        if not re.fullmatch(r"\d{1,2}:\d\d", clock):
            clock = ""
        if label in ("DELAYED","POSTPONED","CANCELED","CANCELLED","SUSPENDED"):
            line = label[:8]
            state = "alert"
        elif state == "in":
            period_label = "OT" if period > 4 else "Q" + str(period)
            line = "HALF" if label == "HALFTIME" else f"{period_label} {clock}".strip()
        elif state == "post":
            line = "FINAL OT" if period > 4 else "FINAL"
        else:
            line = "NEXT"
        yield dict(id=event["id"], kick=kick, state=state, names=names,
                   scores=[score(away),score(home)], line=line,
                   tbd=bool(comp.get("timeValid") is False or "TBD" in info.get("detail","")))


def select(items, now):
    """Keep the final for the evening, then switch to the next matchup."""
    live = [g for g in items if g["state"] == "in"]
    if live:
        return live[0]
    future = sorted((g for g in items if g["state"] in ("pre","alert")
                     and g["kick"] > now-6*3600), key=lambda g:g["kick"])
    final = max((g for g in items if g["state"] == "post"),
                key=lambda g:g["kick"], default=None)
    if final and now-final["kick"] < 16*3600:
        return final
    return future[0] if future else final


def interval(game, now):
    if game and (game["state"] == "in" or
                 (game["state"] in ("pre","alert") and -21600 < game["kick"]-now <= 1800)):
        return 60
    if game and game["state"] == "pre":
        return max(60,min(3600,int(game["kick"]-now-1800)))
    return 3600


def fetch(path):
    from urllib.request import Request, urlopen
    req = Request(BASE + path, headers={"User-Agent":"MatrixStudio-Bears/1.0"})
    with urlopen(req, timeout=15) as response:
        return list(games(json.load(response)))


def update():
    """One lightweight background worker. Never wait on the network in render()."""
    schedule, expires = [], 0
    backoff = 30
    while True:
        try:
            now = time.time()
            if now >= expires:
                schedule = fetch("teams/chi/schedule")
                expires = now + 3600
            weekly = fetch("scoreboard")
            merged = {g["id"]:g for g in schedule + weekly}
            game = select(list(merged.values()), now)
            delay = interval(game, now)
            temp = CACHE.with_suffix(".tmp")
            temp.write_text(json.dumps(dict(game=game, fetched=now, delay=delay)))
            temp.replace(CACHE)
            backoff = 30
        except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
            print("Bears update failed:", exc, flush=True)
            delay = backoff
            backoff = min(600,backoff*2)
        time.sleep(delay)


def cached():
    try:
        record = json.loads(CACHE.read_text())
        age = time.time() - record["fetched"]
        if age < 0 or age > max(1800,record["delay"]*4):
            return None, "OFFLINE"
        return record["game"], "STALE" if age > record["delay"]*2+30 else ""
    except (OSError, ValueError, KeyError, TypeError):
        return None, "OFFLINE"


def draw(image, game, warning=""):
    from PIL import ImageDraw
    from pixels import pixel_text, pixel_width
    d = ImageDraw.Draw(image)
    w,h = image.size
    mid = w//2

    def text(x,y,s,color=WHITE,scale=1,width=None):
        while scale>1 and pixel_width(s,scale)>(width or w):
            scale -= 1
        pixel_text(d,(x-pixel_width(s,scale)//2,y),s,color,scale)

    if not game:
        text(mid,h//2-9,"BEARS",ORANGE)
        text(mid,h//2+2,warning or "NO GAME",ICE)
        return

    away,home = game["names"]
    colors = [ORANGE if name=="CHI" else ICE for name in game["names"]]
    scheduled = game["state"] in ("pre","alert")
    stamp = datetime.fromtimestamp(game["kick"]).astimezone()
    date = stamp.strftime("%a %m/%d")
    kickoff = "TBD" if game["tbd"] else stamp.strftime("%I:%M%p").lstrip("0")
    line = warning or game["line"]
    accent = GOLD if warning or game["state"]=="alert" else GREEN if game["state"]=="in" else WHITE
    if w == 32:
        if scheduled:
            text(mid,2,line,accent)
            text(mid,11,away,colors[0],2)
            text(mid,24,"AT",WHITE)
            text(mid,32,home,colors[1],2)
            text(mid,46,date,ICE)
            text(mid,55,kickoff,GOLD)
        else:
            for i,(team,points) in enumerate(zip(game["names"],game["scores"])):
                y=i*27
                text(mid,y+1,team,colors[i],2)
                text(mid,y+13,points,WHITE,2)
            d.line((5,25,26,25),fill=(35,55,78))
            text(mid,56,line,accent)
    else:
        text(15,1,away,colors[0],2,28)
        text(49,1,home,colors[1],2,28)
        if scheduled:
            text(mid,4,"AT",WHITE)
            text(mid,14,date+" "+kickoff,GOLD)
        else:
            text(15,14,game["scores"][0],WHITE,2)
            text(49,14,game["scores"][1],WHITE,2)
            text(mid,16,"-",ICE)
        text(mid,25,line,accent)


def render_bears(image):
    draw(image,*cached())


if __name__ == "__main__":
    update()
