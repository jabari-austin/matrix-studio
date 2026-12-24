"""Pixel font and weather icons from the original Matrix Studio export."""
from datetime import timedelta

WHITE = (235, 244, 255)
CYAN = (40, 200, 240)
AMBER = (255, 185, 55)
MUTED = (100, 140, 180)
LINE = (28, 44, 58)
PINK = (255, 55, 100)
GREEN = (55, 235, 180)
# Real 3x5 glyphs. Two digits occupy exactly 7 pixels, including the gap.
_PATTERNS = {
'0':'111/101/101/101/111', '1':'010/110/010/010/111',
'2':'111/001/111/100/111', '3':'111/001/111/001/111',
'4':'101/101/111/001/001', '5':'111/100/111/001/111',
'6':'111/100/111/101/111', '7':'111/001/010/010/010',
'8':'111/101/111/101/111', '9':'111/101/111/001/111',
'A':'010/101/111/101/101', 'B':'110/101/110/101/110',
'C':'111/100/100/100/111', 'D':'110/101/101/101/110',
'E':'111/100/110/100/111', 'F':'111/100/110/100/100',
'G':'111/100/101/101/111', 'H':'101/101/111/101/101',
'I':'111/010/010/010/111', 'J':'011/001/001/101/111',
'K':'101/101/110/101/101', 'L':'100/100/100/100/111',
'M':'101/111/111/101/101', 'N':'101/111/111/111/101',
'O':'111/101/101/101/111', 'P':'110/101/110/100/100',
'Q':'111/101/101/111/001', 'R':'110/101/110/101/101',
'S':'111/100/111/001/111', 'T':'111/010/010/010/010',
'U':'101/101/101/101/111', 'V':'101/101/101/101/010',
'W':'101/101/111/111/101', 'X':'101/101/010/101/101',
'Y':'101/101/010/010/010', 'Z':'111/001/010/100/111',
' ':'000/000/000/000/000', ':':'0/1/0/1/0',
'-':'000/000/111/000/000', '/':'001/001/010/100/100',
'°':'11/11/00/00/00', '%':'101/001/010/100/101',
'?':'111/001/010/000/010', '.':'0/0/0/0/1',
}
GLYPHS = {k: v.split('/') for k, v in _PATTERNS.items()}


def pixel_width(text, scale=1):
    return max(0, sum(len(GLYPHS.get(c, GLYPHS['?'])[0]) + 1
                      for c in str(text).upper()) - 1) * scale


def pixel_text(draw, xy, text, color=WHITE, scale=1):
    x, y = xy
    for c in str(text).upper():
        glyph = GLYPHS.get(c, GLYPHS['?'])
        for row, bits in enumerate(glyph):
            for col, bit in enumerate(bits):
                if bit == '1':
                    px, py = x + col * scale, y + row * scale
                    draw.rectangle((px, py, px+scale-1, py+scale-1), fill=color)
        x += (len(glyph[0]) + 1) * scale


def week_dates(now):
    start = now.date() - timedelta(days=(now.weekday()+1) % 7)
    return [start + timedelta(days=i) for i in range(7)]


def builtin_icon(draw, condition):
    if condition == 'Clear night':
        draw.ellipse((42, 7, 57, 22), fill=(195, 210, 240))
        draw.ellipse((47, 5, 60, 18), fill=(0, 0, 0))
        for p in [(39, 7), (59, 10), (60, 24)]:
            draw.point(p, fill=WHITE)
        return
    if condition == 'Sunny':
        draw.ellipse((44, 11, 54, 21), fill=AMBER)
        for a, b in [((49,7),(49,8)),((49,24),(49,25)),((40,16),(41,16)),
                     ((57,16),(58,16)),((42,9),(43,10)),((55,22),(56,23))]:
            draw.line((*a,*b), fill=AMBER)
        return
    if condition == 'Fog':
        for y in (12, 16, 20, 24):
            draw.line((39, y, 59, y), fill=MUTED)
        return
    draw.ellipse((44, 9, 54, 20), fill=(155, 185, 215))
    draw.ellipse((39, 13, 49, 21), fill=(155, 185, 215))
    draw.ellipse((50, 13, 60, 21), fill=(155, 185, 215))
    draw.rectangle((43, 17, 57, 21), fill=(155, 185, 215))
    if condition == 'Rain':
        for x in (43, 49, 55):
            draw.line((x,24,x-1,26), fill=CYAN)
    elif condition == 'Snow':
        for x in (43, 50, 57):
            draw.line((x-1,25,x+1,25), fill=WHITE)
            draw.line((x,24,x,26), fill=WHITE)
    elif condition == 'Storm':
        draw.line((50,22,47,25,51,25,48,28), fill=AMBER, width=1)


