"""KiCad's own BOM and placement file for one kit variant (build.sh outputs).

  variant_lists.py VARIANT BOM_ALL.csv POS_FRONT.csv OUTDIR

with-pico2 keeps everything; without-pico2 leaves U1 (the Pico 2) out.
"""
import csv, sys

variant, bom, pos, out = sys.argv[1:]
assert variant in ("with-pico2", "without-pico2"), variant
drop = {"U1"} if variant == "without-pico2" else set()
for src, dst, col in ((bom, "toh_pico2_dev2_bom.csv", "Refs"), (pos, "toh_pico2_dev2_pos.csv", "Ref")):
    rows = list(csv.DictReader(open(src)))
    with open(f"{out}/{dst}", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(r for r in rows if r[col].strip() not in drop)
