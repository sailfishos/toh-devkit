"""Jolla logo -> silkscreen runs for gen_pcb.py.

Reads lib/jolla_logo.svg (Jolla's vector logo, as on jolla.com) and writes lib/jolla_logo_runs.json: the
logo as horizontal runs of dark cells on a fine grid, which gen_pcb.py merges into one filled silkscreen
shape. The SVG is rasterised at high resolution with rsvg-convert first. Run it only when the logo changes
(it needs Pillow and rsvg-convert; the build doesn't):  python3 logo.py
"""
import json, os, subprocess, tempfile
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "..", "lib")
COLS = 480                       # grid columns across the logo: about 0.03 mm a cell at 14 mm wide

_png = os.path.join(tempfile.mkdtemp(), "logo.png")
subprocess.run(["rsvg-convert", "-w", "4800", "-b", "white", os.path.join(LIB, "jolla_logo.svg"), "-o", _png], check=True)
img = Image.open(_png).convert("RGBA")
bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
grey = Image.alpha_composite(bg, img).convert("L")
box = grey.point(lambda v: 255 if v < 128 else 0).getbbox()     # crop to the ink
grey = grey.crop(box)
rows = round(COLS * grey.height / grey.width)
small = grey.resize((COLS, rows), Image.LANCZOS)
px = small.load()
runs = []
for y in range(rows):
    x = 0
    while x < COLS:
        if px[x, y] < 128:
            x0 = x
            while x < COLS and px[x, y] < 128:
                x += 1
            runs.append([y, x0, x])
        else:
            x += 1
json.dump({"source": "lib/jolla_logo.svg (Jolla's vector logo)", "cols": COLS, "rows": rows, "runs": runs},
          open(os.path.join(LIB, "jolla_logo_runs.json"), "w"), separators=(",", ":"))
print(f"{COLS} x {rows} cells, {len(runs)} runs")
