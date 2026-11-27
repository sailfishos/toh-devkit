"""Board files for the per-variant renders (build.sh outputs).

  variant_boards.py BOARD.kicad_pcb OUTDIR

Writes OUTDIR/with-pico2.kicad_pcb (the board as it is) and OUTDIR/without-pico2.kicad_pcb (U1's 3D
model hidden, so the Pico 2's bare pads show), each also as <variant>_cover_solid / _cover_xray with the
3D-printable cover shown. OUTDIR needs lib/ and mech/ links next to them (${KIPRJMOD}).
"""
import re, sys

src, out = sys.argv[1], sys.argv[2]
s = open(src).read()
i = s.index('(property "Reference" "U1"')
start = s.rfind("(footprint ", 0, i)
end = s.find("\n\t(footprint ", i)
end = len(s) if end < 0 else end
m = re.compile(r'\(model "\$\{KICAD\d*_3DMODEL_DIR\}/Module\.3dshapes/RaspberryPi_Pico[^"]*"').search(s, start, end)
assert m, "U1's 3D model not found"
boards = {"with-pico2": s, "without-pico2": s[:m.end()] + " (hide yes)" + s[m.end():]}
for v, b in boards.items():
    open(f"{out}/{v}.kicad_pcb", "w").write(b)
    for name, op in (("solid", "1.0"), ("xray", "0.45")):
        t, n = re.subn(r'(\(model "\$\{KIPRJMOD\}/mech/cover\.step"\s*)\(hide yes\)\s*\(opacity [\d.]+\)',
                       r'\g<1>(opacity %s)' % op, b)
        assert n == 1, "cover model not found"
        open(f"{out}/{v}_cover_{name}.kicad_pcb", "w").write(t)
