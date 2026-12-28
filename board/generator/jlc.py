"""JLCPCB assembly files: BOM (Comment, Designator, Footprint, LCSC Part #) and CPL
(Designator, Mid X, Mid Y, Layer, Rotation) from design.py's LCSC table and a KiCad
position file exported with --side both. Parts without an LCSC entry are not assembled
by JLC and are listed as such.

Usage: jlc.py POS.csv OUT_PREFIX [VARIANT]   (VARIANT: a key of design.JLC_VARIANTS; default without-pico2)
"""
import csv, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import math
import design
from design import PARTS, JLC_ROT, JLC_VARIANTS
JLC_ORIGIN = getattr(design, "JLC_ORIGIN", {})   # bottom-side parts aren't handled: only set it for top-side ones

pos_file, out = sys.argv[1], sys.argv[2]
variant = sys.argv[3] if len(sys.argv) > 3 else "without-pico2"
LCSC = {**design.LCSC, **JLC_VARIANTS[variant]}
rows = {r["Ref"]: r for r in csv.DictReader(open(pos_file))}

missing = [r for r in LCSC if r not in PARTS]
assert not missing, f"LCSC entries for unknown parts: {missing}"
placed = [r for r in LCSC if r not in rows]
assert not placed, f"no position for: {placed}"

# BOM: one line per LCSC # (JLC's BOM tool flags two lines with the same part, e.g. "10k" and
# "10k 1%", or RPi's two names for the same 0402 footprint); comment = the most specific value, or the
# footprint's name when the parts' values are unrelated (J2 / J7: different pin names, the same socket)
groups, info = {}, {}
for ref, code in LCSC.items():
    lib_id, value, fp, extra = PARTS[ref]
    groups.setdefault(code, []).append(ref)
    v, f = info.get(code, ("", fp.split(":")[1]))
    if v and value not in v and v not in value:
        info[code] = (f, f)                      # unrelated values (e.g. two sockets' pin names): name the footprint
    else:
        info[code] = (value if len(value) > len(v) else v, f)


def natkey(r):
    m = re.match(r"([A-Z]+)(\d+)", r)
    return (m.group(1), int(m.group(2)))


with open(f"{out}_bom_jlc.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Comment", "Designator", "Footprint", "JLCPCB Part #"])   # the header JLC's BOM tool reads
    for code, refs in sorted(groups.items(), key=lambda kv: natkey(min(kv[1], key=natkey))):
        value, fp = info[code]
        w.writerow([value, ",".join(sorted(refs, key=natkey)), fp, code])

# CPL: KiCad positions (gerber coordinates); rotation corrected where JLC's part model
# is oriented differently from the KiCad footprint
with open(f"{out}_cpl_jlc.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    for ref in sorted(LCSC, key=natkey):
        r = rows[ref]
        rot = float(r["Rot"])
        x, y = float(r["PosX"]), float(r["PosY"])
        fp = PARTS[ref][2].split(":")[1]
        for pat, (dx, dy) in JLC_ORIGIN.items():     # footprint frame (y down) -> position file (y up, CCW)
            if re.search(pat, fp):
                a = math.radians(rot)
                x += dx * math.cos(a) + dy * math.sin(a)
                y += dx * math.sin(a) - dy * math.cos(a)
        for pat, d in JLC_ROT.items():
            if re.search(pat, fp):
                rot += d
        w.writerow([ref, f'{x:.4f}mm', f'{y:.4f}mm',
                    "Top" if r["Side"] == "top" else "Bottom", f"{rot % 360:.1f}"])

skipped = sorted((r for r in PARTS if r not in LCSC), key=natkey)
# Parts deliberately not assembled by JLC: the pogo pads and J4's wire pads (bare copper), the solder
# jumpers, and the Pico 2 in the without-pico2 variant. Any other part without an LCSC number would be
# missing from the assembled board: say so loudly.
NOT_BY_JLC = {"J4", "J10", "JP1", "JP2", "JP3", "JP4", "JP5", "R30", "TP1", "TP2", "TP3", "TP4", "U1"}   # copper only (pads, solder jumpers), R30 not fitted
unexpected = [r for r in skipped if r not in NOT_BY_JLC]
if unexpected:
    print(f"WARNING: no LCSC part number for {', '.join(unexpected)}: JLC won't place them. Add them to LCSC in design.py "
          f"(or to NOT_BY_JLC in jlc.py if they're meant to be fitted by hand).")
print(f"JLC {variant}: {len(LCSC)} parts in {len(groups)} BOM lines; not assembled by JLC: {', '.join(skipped) or '-'}")
