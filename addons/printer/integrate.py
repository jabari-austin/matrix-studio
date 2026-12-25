"""Prepare changes in a staging directory, leaving the original project alone.

Works with or without the bears add-on, in either order.
"""
import sys
from pathlib import Path

EDITS = {
    "program.py": [
        ("TITLES = {", 'TITLES = {\n    "printer": "3D printer",'),
        ("def temperature():", '''_read = read


def read():
    p = _read()
    if not any(row["id"]=="printer" for row in p["rows"]) and len(p["rows"])<32:
        p["rows"].append(dict(id="printer",kind="printer",name="3D printer",seconds=8,enabled=False))
    return p


def temperature():'''),
    ],
    "views.py": [
        ('    if kind == "health":', '''    if kind == "printer":
        from printer import render_printer
        render_printer(image)
    elif kind == "health":'''),
    ],
    "player.py": [
        ("from orientation import pose, rotation\n",
         "from orientation import pose, rotation\nfrom printer import showing\n"),
        ("        keys = list(active)\n", '''        if len(active) > 1 and not config["hold"] and not showing():
            active.pop("printer", None)
        keys = list(active)
'''),
    ],
    "web/app.js": [("const icons = {", 'const icons = {printer:"3DP",')],
}


def prepare(src, dst):
    dst.mkdir(exist_ok=True)
    for name, changes in EDITS.items():
        s = (src/name).read_text(encoding="utf8")
        for before, after in changes:
            if s.count(before)!=1 or after in s:
                raise SystemExit(f"Already installed or unsupported version of {name}. No files changed.")
            s = s.replace(before,after)
        if name.endswith(".py"):
            compile(s,name,"exec")
        (dst/Path(name).name).write_text(s,encoding="utf8")


if __name__=="__main__":
    prepare(Path(sys.argv[1]),Path(sys.argv[2]))
