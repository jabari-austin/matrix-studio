"""Generate small RGB frames offline. Run python3 build_cube.py [2|3]."""
import math
import sys
import zlib
from pathlib import Path

from PIL import Image, ImageDraw

SCALE = 10
COUNT = 96
COLORS = {
    "R": (255, 24, 26), "O": (255, 90, 5), "Y": (255, 202, 8),
    "G": (6, 246, 86), "C": (0, 198, 255), "B": (32, 75, 255),
    "P": (191, 34, 255), "W": (214, 243, 255),
}
# The colored stickers are fixed to the cube, including the rear faces.
FACES = [
    ((0,0,1), (1,0,0), (0,1,0), "RCRORRRGY"),
    ((1,0,0), (0,0,-1), (0,1,0), "BCBYBBCGP"),
    ((0,0,-1), (-1,0,0), (0,1,0), "YGCWPOGYO"),
    ((-1,0,0), (0,0,1), (0,1,0), "GPRCGBROY"),
    ((0,-1,0), (1,0,0), (0,0,1), "GYGBGCGOG"),
    ((0,1,0), (1,0,0), (0,0,-1), "CPWGRYBCY"),
]


def frame(t, grid=3):
    # Ease into one turn and rock the cube slightly to show the top and bottom.
    phase = min(1, max(0, (t-.04)/.88))
    yaw = -math.pi/4 + math.tau*(phase-math.sin(math.tau*phase)*0.115)
    pitch = math.radians(12 + 21*math.cos(math.tau*phase))
    scale = 9.05 * min(1, 0.75+2.5*t)
    cy, sy = math.cos(yaw), math.sin(yaw)
    cx, sx = math.cos(pitch), math.sin(pitch)

    def turn(p):
        x, y, z = p
        depth = z*cy - x*sy
        return x*cy + z*sy, y*cx + depth*sx, depth*cx - y*sx

    img = Image.new("RGB", (32*SCALE, 32*SCALE))
    d = ImageDraw.Draw(img)
    for normal, u, v, pattern in FACES:
        exposure = turn(normal)[2]
        if exposure <= 0:
            continue

        def project(a, b):
            pt = tuple(n + a*i + b*j for n,i,j in zip(normal,u,v))
            x,y,_ = turn(pt)
            return (round((16+x*scale)*SCALE),round((16+y*scale)*SCALE))

        # A dark grid remains visible after downsampling to the actual LEDs.
        for row in range(grid):
            for col in range(grid):
                x, y = 2*col/grid-1, 2*row/grid-1
                gap = 0.058
                left, right = x+gap, x+2/grid-gap
                top, bottom = y+gap, y+2/grid-gap
                points = [project(left, top),project(right, top),
                          project(right, bottom),project(left, bottom)]
                rgb = COLORS[pattern[round(row*2/(grid-1))*3 + round(col*2/(grid-1))]]
                light = (0.53+0.47*exposure)*min(1,0.18+10*t,(1-t)*17)
                d.polygon(points, fill=tuple(round(c*light) for c in rgb))
    return img.resize((32,32),Image.Resampling.BOX)


if __name__ == "__main__":
    grid = int(sys.argv[1]) if len(sys.argv)>1 else 3
    if grid not in (2,3):
        raise SystemExit("Choose 2 or 3")
    raw = b"".join(frame(i/(COUNT-1),grid).tobytes() for i in range(COUNT))
    Path(__file__).with_name("cube.rgbz").write_bytes(zlib.compress(raw,9))
