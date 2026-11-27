"""Fail if a footprint that represents a real part has no 3D model, or its model file
doesn't resolve (stock ${KICADn_3DMODEL_DIR}, ${KIPRJMOD} or kicad-embed://).
Bare-copper footprints (mounting holes, test pads, the TOH pogo pads, the charge-input pads J4) are exempt.

Run with KiCad's bundled python:  check_3d.py BOARD.kicad_pcb
"""
import os, re, sys
import pcbnew

EXEMPT = re.compile(r"^(H\d+|MH\d+|TH\d+|TP\d+|J10|J4|JP\d+|PROTO\d+|FID\d+)$")   # holes, screw holes, tooling holes, test pads, TOH pogo pads, SWD / utility / charge-input pads, prototyping grid
D3 = os.path.join(os.environ.get("KICAD_SHARE") or os.path.join(os.environ.get("KICAD_APP", "/Applications/KiCad/KiCad.app"), "Contents/SharedSupport"), "3dmodels")

path = sys.argv[1]
board = pcbnew.LoadBoard(path)
prj = os.path.dirname(os.path.abspath(path))
embedded = set(re.findall(r'\(file\s*\(name "([^"]+)"\)', open(path).read()))
problems = []
for fp in board.GetFootprints():
    ref = fp.GetReference()
    if EXEMPT.match(ref):
        continue
    models = list(fp.Models())
    if not models:
        problems.append(f"{ref}: no 3D model")
    for m in models:
        f = m.m_Filename
        if f.startswith("kicad-embed://"):
            ok = f[len("kicad-embed://"):] in embedded
        else:
            ok = os.path.exists(re.sub(r"\$\{KICAD\d*_3DMODEL_DIR\}", D3, f).replace("${KIPRJMOD}", prj))
        if not ok:
            problems.append(f"{ref}: model not found: {f}")
if problems:
    print("3D model check FAILED:\n  " + "\n  ".join(problems))
    sys.exit(1)
print(f"3D model check ok ({len(board.GetFootprints())} footprints)")
