"""Prepare changes in a staging directory, leaving the original project alone."""
import sys
from pathlib import Path


def prepare(src, dst):
    dst.mkdir(exist_ok=True)
    def edit(name, before, after):
        path = dst / Path(name).name
        s = (src/name).read_text(encoding="utf8")
        if s.count(before)!=1 or "bears" in s.lower():
            raise SystemExit(f"Already installed or unsupported version of {name}. No files changed.")
        result = s.replace(before,after)
        if name.endswith(".py"):
            compile(result,name,"exec")
        path.write_text(result,encoding="utf8")

    edit("program.py", "TITLES = {", 'TITLES = {\n    "bears": "Chicago Bears",')
    program = dst/"program.py"
    old = 'return validate(json.loads(FILE.read_text(encoding="utf8"))) if FILE.exists() else defaults()'
    new = '''p = validate(json.loads(FILE.read_text(encoding="utf8"))) if FILE.exists() else defaults()
    if not any(row["id"]=="bears" for row in p["rows"]) and len(p["rows"])<32:
        p["rows"].append(dict(id="bears",kind="bears",name="Chicago Bears",seconds=8,enabled=False))
    return p'''
    s=program.read_text()
    if old not in s:
        raise SystemExit("Unexpected playlist loader. No files changed.")
    s=s.replace(old,new)
    compile(s,"program.py","exec")
    program.write_text(s)

    edit("views.py", "    if kind in WEATHER and (not data", '''    if kind == "bears":
        from bears import render_bears
        render_bears(image)
    elif kind in WEATHER and (not data''')
    edit("web/app.js","const icons = {",'const icons = {bears:"CHI",')


if __name__=="__main__":
    prepare(Path(sys.argv[1]),Path(sys.argv[2]))
