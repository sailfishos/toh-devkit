"""Generate the project-local symbol library (the pogo pads and the Pico 2) and the footprints the
board uses that KiCad's stock libraries don't have."""
import sys, os
from design import LIB, SOCKETS_1X10, SOCKET_1X10, SOCKETS_1X3, SOCKET_1X3
import re as _rs


def _socket_h(txt, h):
    """Scale KiCad's 8.5 mm SMD socket model to a body h mm tall (the feet stay on the board)."""
    out, n = _rs.subn(r"\(scale\s*\(xyz 1 1 1\)\s*\)", f"(scale (xyz 1 1 {h / 8.5:.4f}))", txt)
    assert n == 1, n
    return out

OUT = sys.argv[1]
os.makedirs(f"{OUT}/{LIB}.pretty", exist_ok=True)


def pin(num, name, etype, x, y, ang, length=2.54, hidden=False):
    h = " hide" if hidden else ""
    return (f'      (pin {etype} line (at {x} {y} {ang}) (length {length}){h}\n'
            f'        (name "{name}" (effects (font (size 1.27 1.27))))\n'
            f'        (number "{num}" (effects (font (size 1.27 1.27)))))\n')


def symbol(name, ref, value, fp, desc, ds, body, pins, kw=""):
    return f'''  (symbol "{name}" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)
    (property "Reference" "{ref}" (at {body[0]} {body[3] + 2.54} 0) (effects (font (size 1.27 1.27)) (justify left)))
    (property "Value" "{value}" (at {body[0]} {body[1] - 2.54} 0) (effects (font (size 1.27 1.27)) (justify left)))
    (property "Footprint" "{fp}" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (property "Datasheet" "{ds}" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (property "Description" "{desc}" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (property "ki_keywords" "{kw}" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (symbol "{name}_0_1"
      (rectangle (start {body[0]} {body[3]}) (end {body[2]} {body[1]}) (stroke (width 0.254) (type default)) (fill (type background)))
    )
    (symbol "{name}_1_1"
{"".join(pins)}    )
  )
'''


# --- JP2601 TOH pogo pads (numbering as on the phone, seen from behind) -------------
PL = [("1", "PWR_IN", "passive"), ("2", "GND", "passive"), ("3", "ID", "passive"), ("4", "INT", "passive"),
      ("5", "SCL", "passive"), ("6", "SDA", "passive"), ("7", "PWR_OUT_5V", "passive")]
pins = [pin(n, nm, t, -10.16, 7.62 - 2.54 * i, 0, 5.08) for i, (n, nm, t) in enumerate(PL)]
pogo = symbol("TOH_Pogo_JP2601", "J", "TOH pogo pads", f"{LIB}:TOH_Pogo_JP2601",
              "Jolla Phone (2026) JP2601 TOH pogo contact pads. 1: power in (5-9 V, charging), 2: GND, 3: ID, 4: INT, 5: SCL, 6: SDA (3.3 V I2C), 7: 5 V out (max 1 A)",
              "https://docs.sailfishos.org/Develop/Hardware/JP2601-TOH/",
              (-5.08, -10.16, 7.62, 10.16), pins, "TOH Jolla pogo")

# Raspberry Pi Pico (2): KiCad's stock MCU_Module:RaspberryPi_Pico_Debug (same pinout for the Pico 2,
# plus the SWD pins D1-D3), with
# its GND / AGND pins typed power input: the stock symbol makes them power outputs, which ERC then
# reports against each other and against the board's GND flag.
import re as _re0
KICAD_SHARE = os.environ.get("KICAD_SHARE") or os.path.join(os.environ.get("KICAD_APP", "/Applications/KiCad/KiCad.app"), "Contents/SharedSupport")   # KiCad's stock libraries (Linux: e.g. /usr/share/kicad)
_ml = open(os.path.join(KICAD_SHARE, "symbols/MCU_Module.kicad_sym")).read()


def _block(txt, start):
    depth, j = 0, start
    while True:
        depth += {"(": 1, ")": -1}.get(txt[j], 0)
        j += 1
        if depth == 0:
            return txt[start:j]


_pico = _block(_ml, _ml.index('(symbol "RaspberryPi_Pico_Debug"'))     # the variant with the SWD pins D1-D3
_pico = _pico.replace('"RaspberryPi_Pico_Debug', '"RaspberryPi_Pico2')
_pico = _re0.sub(r'\(pin power_out (\w+)((?:(?!\(pin ).)*?\(name "(?:GND|AGND)")', r'(pin power_in \1\2', _pico, flags=_re0.S)
assert _pico.count("(pin power_out") == 2, "only 3V3(OUT) and VBUS stay power outputs"
# the stock symbol draws the module's own VBUS -> VSYS diode right under the VSYS / VBUS pin names, which it
# then overlaps (nothing on top of anything); drop that little drawing (the note on the sheet says it)
def _poly_pts(b):
    return [(float(x), float(y)) for x, y in _re0.findall(r'\(xy ([-\d.]+) ([-\d.]+)\)', b)]
_n0 = len(_pico)
for _m in list(_re0.finditer(r'\(polyline\s', _pico))[::-1]:
    _b = _block(_pico, _m.start())
    _pts = _poly_pts(_b)
    if _pts and all(-5.2 < x < 0.2 and 30.0 < y < 34.4 for x, y in _pts):
        _pico = _pico[:_m.start()] + _pico[_m.start() + len(_b):]
assert len(_pico) < _n0, "the VBUS / VSYS diode drawing moved: check the symbol"
with open(f"{OUT}/{LIB}.kicad_sym", "w") as f:
    f.write(f'(kicad_symbol_lib (version 20231120) (generator "jolla_gen")\n{pogo}{_pico})\n')



# --- footprint helpers ------------------------------------------------------------
def line(a, b, layer, w):
    return f'  (fp_line (start {a[0]} {a[1]}) (end {b[0]} {b[1]}) (stroke (width {w}) (type solid)) (layer "{layer}"))\n'


def rect(xa, ya, xb, yb, layer, w):
    return f'  (fp_rect (start {xa} {ya}) (end {xb} {yb}) (stroke (width {w}) (type solid)) (fill no) (layer "{layer}"))\n'


# pogo pad footprint, drawn as it sits on the TOH board seen from behind the phone
# (= KiCad top view): pads on B.Cu facing the phone, pins 3/5/7 to the right of pin 1,
# pins 2/4/6 below. Placed WITHOUT flipping. Origin = pin 1, pitch 2.90 mm.
pp = ""
for n in range(1, 8):
    col, row = (n - 1) // 2, (n - 1) % 2
    pp += f'  (pad "{n}" smd circle (at {2.9 * col:.2f} {2.9 * row:.2f}) (size 2.0 2.0) (layers "B.Cu" "B.Mask"))\n'
pg = rect(-1.5, -1.5, 10.2, 4.4, "B.CrtYd", 0.05) + rect(-1.3, -1.3, 10.0, 4.2, "B.Fab", 0.1)
pg += line((-1.6, -1.6), (-1.6, -0.6), "B.SilkS", 0.12)   # pin-1 corner mark
fpp = f'''(footprint "TOH_Pogo_JP2601" (version 20240108) (generator "jolla_gen")
  (layer "F.Cu")
  (descr "Jolla Phone (2026) JP2601 TOH contact pads for the phone's pogo pins, 2.90 mm pitch, on B.Cu (phone side). Drawn in the behind-the-phone view; place unflipped.")
  (tags "TOH Jolla pogo")
  (property "Reference" "J**" (at 4.35 -2.6) (layer "B.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12)) (justify mirror)))
  (property "Value" "TOH pogo pads" (at 4.35 5.4) (layer "B.Fab") (effects (font (size 0.8 0.8) (thickness 0.12)) (justify mirror)))
  (attr smd)
{pg}{pp})
'''
with open(f"{OUT}/{LIB}.pretty/TOH_Pogo_JP2601.kicad_mod", "w") as f:
    f.write(fpp)
# cover: board-only footprint that just carries the 3D-printable cover (../mech/cover.py) for
# the 3D view. Placed at TOH (0, 0) by add_cover.py; hidden by default, half transparent.
fpc = """(footprint "TOH_Cover" (version 20240108) (generator "jolla_gen")
  (layer "F.Cu")
  (descr "3D-printable TOH cover (mech/cover.py), for the 3D view only. Origin = TOH (0, 0). Show it via footprint properties > 3D models.")
  (tags "TOH cover mechanical")
  (property "Reference" "COVER1" (at 37 -2) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
  (property "Value" "TOH cover" (at 37 -4) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
  (attr board_only exclude_from_pos_files exclude_from_bom)
  (model "${KIPRJMOD}/mech/cover.step" (hide yes) (opacity 0.5) (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))
)
"""
with open(f"{OUT}/{LIB}.pretty/TOH_Cover.kicad_mod", "w") as f:
    f.write(fpc)
# --- JLC tooling hole ------------------------------------------------------------------
# For Economic PCBA: 1.152 mm non-plated, solder mask 0.148 mm larger
# (https://jlcpcb.com/help/article/How-to-add-tooling-holes-for-PCB-assembly-order).
fth = """(footprint "JLC_ToolingHole_1.152mm" (version 20240108) (generator "toh-gen")
  (layer "F.Cu")
  (descr "JLCPCB tooling hole for PCB assembly: 1.152 mm NPTH, 0.148 mm solder mask expansion")
  (tags "JLC tooling hole NPTH")
  (property "Reference" "TH**" (at 0 -1.5) (layer "F.Fab") (hide yes) (effects (font (size 0.6 0.6) (thickness 0.1))))
  (property "Value" "tooling hole" (at 0 1.5) (layer "F.Fab") (hide yes) (effects (font (size 0.6 0.6) (thickness 0.1))))
  (attr board_only exclude_from_pos_files exclude_from_bom)
  (pad "" np_thru_hole circle (at 0 0) (size 1.152 1.152) (drill 1.152) (layers "*.Cu" "*.Mask") (solder_mask_margin 0.148))
)
"""
with open(f"{OUT}/{LIB}.pretty/JLC_ToolingHole_1.152mm.kicad_mod", "w") as f:
    f.write(fth)
# --- M1.4 screw hole ----------------------------------------------------------------------
# The two bottom screw inserts' holes, drilled (review: all holes drilled; they were milled outline
# circles). 1.6 mm NPTH, M1.4 clearance. The courtyard is the cover's 3.6 mm screw boss, which
# clamps the board round the hole: no part may sit under it.
fmh = """(footprint "MountingHole_1.6mm_M1.4" (version 20240108) (generator "toh-gen")
  (layer "F.Cu")
  (descr "M1.4 screw hole: 1.6 mm NPTH; courtyard = the cover's 3.6 mm screw boss")
  (tags "mounting hole M1.4 NPTH")
  (property "Reference" "MH**" (at 0 -2.4) (layer "F.Fab") (hide yes) (effects (font (size 0.6 0.6) (thickness 0.1))))
  (property "Value" "M1.4" (at 0 2.4) (layer "F.Fab") (hide yes) (effects (font (size 0.6 0.6) (thickness 0.1))))
  (attr board_only exclude_from_pos_files exclude_from_bom)
  (fp_circle (center 0 0) (end 1.8 0) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))
  (fp_circle (center 0 0) (end 1.8 0) (stroke (width 0.1) (type solid)) (fill none) (layer "Cmts.User"))
  (pad "" np_thru_hole circle (at 0 0) (size 1.6 1.6) (drill 1.6) (layers "*.Cu" "*.Mask"))
)
"""
with open(f"{OUT}/{LIB}.pretty/MountingHole_1.6mm_M1.4.kicad_mod", "w") as f:
    f.write(fmh)
# --- 2-pad SMD pair for power wires (J4: GND, CHG_IN on the pogo tongue): 2.2 x 1.8 mm pads 3.3 mm apart
fpair = f"""(footprint "PadPair_P3.3mm_SMD_2.2x1.8" (version 20240108) (generator "jolla_gen")
  (layer "F.Cu")
  (descr "2 SMD pads 2.2 x 1.8 mm, 3.3 mm apart along x, for soldering power wires; pad 1 square")
  (tags "pad pair wire SMD")
  (property "Reference" "J**" (at 1.65 -2) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
  (property "Value" "PadPair" (at 1.65 2) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
  (attr smd exclude_from_pos_files exclude_from_bom)
{rect(-1.35, -1.15, 4.65, 1.15, "F.CrtYd", 0.05)}  (pad "1" smd rect (at 0 0) (size 2.2 1.8) (layers "F.Cu" "F.Paste" "F.Mask"))
  (pad "2" smd roundrect (at 3.3 0) (size 2.2 1.8) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.25))
)
"""
with open(f"{OUT}/{LIB}.pretty/PadPair_P3.3mm_SMD_2.2x1.8.kicad_mod", "w") as f:
    f.write(fpair)
# --- one such pad (TP3 / TP4: the Qwiic port's 3V3 / GND), so they look like J4's
fone = f"""(footprint "WirePad_SMD_2.2x1.8" (version 20240108) (generator "jolla_gen")
  (layer "F.Cu")
  (descr "one SMD pad 2.2 x 1.8 mm for a soldered wire, as PadPair_P3.3mm_SMD_2.2x1.8's")
  (tags "pad wire SMD test")
  (property "Reference" "TP**" (at 0 -2) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
  (property "Value" "WirePad" (at 0 2) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
  (attr smd exclude_from_pos_files exclude_from_bom)
{rect(-1.35, -1.15, 1.35, 1.15, "F.CrtYd", 0.05)}  (pad "1" smd roundrect (at 0 0) (size 2.2 1.8) (layers "F.Cu" "F.Mask") (roundrect_rratio 0.25))
)
"""
with open(f"{OUT}/{LIB}.pretty/WirePad_SMD_2.2x1.8.kicad_mod", "w") as f:
    f.write(fone)

# --- Raspberry Pi Pico 2, castellated, laid out for clumsy hand soldering ---------------
# From KiCad's stock RaspberryPi_Pico_SMD_HandSolder (Raspberry Pi's land pattern; it says it
# supports the Pico 2), keeping its keep-outs under the module's own test points, its USB cable
# keep-out. Changed for hand soldering:
# - every castellation pad runs from the stock pad's inner end (x 8.09) to 2.0 mm past the module's
#   edge (x 12.5; stock: 0.8 mm past), a big target for the iron, the same on both rows so the module's
#   place is plain (pins 1-20 once reached 3.5 mm past, for a pin header on them; the headers have their
#   own row since, and the long pads were longer than needed); all rounded alike, pin 1 (GP0)
#   too (the square one looked out of place): the board's "GP0" label marks pin 1;
# - solder paste as Raspberry Pi's stencil (the stock apertures), so JLC can reflow the module on
#   (the with-pico kit variant) or, on a hand-soldered board, the pads come pre-tinned;
# - four 2.2 mm alignment holes (NPTH) under the module's own 2.1 mm mounting holes (+-5.7, +-23.5):
#   two M2 screws or pins through both hold the module in place while it is tacked and soldered;
# - silkscreen: the module's bottom end, for lining it up, and "PICO 2" along it (pin 1 is labelled GP0 on the board);
# - the SWD pads D1-D3 (SWCLK, GND, SWDIO, under the debug holes at the module's bottom end) kept and
#   lengthened the same way, 2.0 mm past the module's end.
import re as _re
_stock = os.path.join(KICAD_SHARE, "footprints/Module.pretty/RaspberryPi_Pico_SMD_HandSolder.kicad_mod")
_txt = open(_stock).read()


def _drop_blocks(txt, head, keep):
    """Remove each top-level (head ...) block for which keep(block) is False."""
    out, i = [], 0
    for m in _re.finditer(r'\n\t\(' + head + r'\b', txt):
        if m.start() < i:
            continue
        depth, j = 0, m.start() + 2
        while True:
            depth += {"(": 1, ")": -1}.get(txt[j], 0)
            j += 1
            if depth == 0:
                break
        if not keep(txt[m.start():j]):
            out.append(txt[i:m.start()]); i = j
    return "".join(out) + txt[i:]


# keep Raspberry Pi's solder-paste apertures (paste-only pads: one per castellation and debug pad, over the
# module's edge, not on our long pad extensions); drop the rest, the four holes for the USB receptacle's pegs
# too (nothing sticks out of the Pico 2's underside there; checked on a real one, 2026-12-08)
_txt = _drop_blocks(_txt, "pad", lambda b: _re.search(r'\(layers "F\.Paste"\)', b) is not None)
assert _txt.count("np_thru_hole") == 0 and _txt.count('(layers "F.Paste")') == 43, _txt.count('(layers "F.Paste")')
_txt = _drop_blocks(_txt, r"(fp_line|fp_poly|fp_circle|fp_arc|fp_rect)", lambda b: '(layer "F.SilkS")' not in b and '(layer "F.CrtYd")' not in b)
_txt = _txt.replace('(footprint "RaspberryPi_Pico_SMD_HandSolder"', '(footprint "RaspberryPi_Pico2_SMD_Castellated"', 1)
PICO_PAD = (8.09, 12.5)                 # pad inner / outer end, |x| (mm), pins 21-40
PICO_PAD_L = PICO_PAD                   # pins 1-20 (the north row on the TOH): the same
_cx, _len = sum(PICO_PAD) / 2, PICO_PAD[1] - PICO_PAD[0]
_cxl, _lenl = sum(PICO_PAD_L) / 2, PICO_PAD_L[1] - PICO_PAD_L[0]
_new = []
for n in range(1, 41):
    x = -_cxl if n <= 20 else _cx
    ln = _lenl if n <= 20 else _len
    y = -24.13 + 2.54 * (n - 1) if n <= 20 else 24.13 - 2.54 * (n - 21)
    _new.append(f'\t(pad "{n}" smd roundrect (at {x:.3f} {y:.2f}) (size {ln:.2f} 1.6) (layers "F.Cu" "F.Mask") (roundrect_rratio 0.25))')
PICO_D = (22.3, 27.5)                   # SWD pads' inner / outer ends, y (stock: 22.3 .. 25.5; module end 25.5)
for n, x in (("D1", -2.54), ("D2", 0.0), ("D3", 2.54)):
    _new.append(f'\t(pad "{n}" smd roundrect (at {x} {sum(PICO_D) / 2:.2f}) (size 1.6 {PICO_D[1] - PICO_D[0]:.2f}) (layers "F.Cu" "F.Mask") (roundrect_rratio 0.25))')
for (hx, hy) in [(-5.7, -23.5), (5.7, -23.5), (-5.7, 23.5), (5.7, 23.5)]:
    _new.append(f'\t(pad "" np_thru_hole circle (at {hx} {hy}) (size 2.2 2.2) (drill 2.2) (layers "*.Cu" "*.Mask"))')
# the north row's courtyard ends 0.1 mm past the module's edge, not past its pads: the pads' outer ends
# carry J5's female header (its holes and courtyard)
_cy, _cyl = PICO_PAD[1] + 0.25, 10.6
_new.append(f'\t(fp_poly (pts (xy -4.5 -27.3) (xy 4.5 -27.3) (xy 4.5 -25.75) (xy {_cy} -25.75) (xy {_cy} 25.75) (xy 3.6 25.75) (xy 3.6 {PICO_D[1] + 0.25}) (xy -3.6 {PICO_D[1] + 0.25}) (xy -3.6 25.75) (xy -{_cyl} 25.75) (xy -{_cyl} -25.75) (xy -4.5 -25.75))'
            ' (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))')
for (xa, xb) in ((-7.4, -3.6), (3.6, 7.4)):         # the module's bottom end, either side of the SWD pads
    _new.append(f'\t(fp_line (start {xa} 25.5) (end {xb} 25.5) (stroke (width 0.15) (type solid)) (layer "F.SilkS"))')
# (no pin-1 dot: the board labels pin 1 GP0 right there, 2026-11-24)
# (no "USB" text: confusing on the board)
_new.append('\t(fp_text user "PICO 2" (at 0 0 90) (layer "F.SilkS") (effects (font (size 1.5 1.5) (thickness 0.2))))')
_i = _txt.index("\n\t(zone")
_txt = _txt[:_i] + "\n" + "\n".join(_new) + _txt[_i:]
_txt = _txt.replace('(at 11.7475 24.765 0)', '(at 13.5 24.765 0)')
with open(f"{OUT}/{LIB}.pretty/RaspberryPi_Pico2_SMD_Castellated.kicad_mod", "w") as f:
    f.write(_txt)

# J5 / J6 (north of the Pico's pin labels): KiCad's stock 1x10 SMD socket, its courtyard
# trimmed to just short of the body's ends so the two butted sockets don't overlap. Its feet as the chosen part's
# (design.SOCKET_1X10: _Pin1Right for YQ, _Pin1Left for ZQ)
_s10 = f"PinSocket_1x10_P2.54mm_Vertical_SMD_{SOCKETS_1X10[SOCKET_1X10][1]}"
_sb = open(f"{os.path.dirname(os.path.dirname(_stock))}/Connector_PinSocket_2.54mm.pretty/{_s10}.kicad_mod").read()
_sb = _drop_blocks(_sb, r"(fp_line|fp_poly|fp_circle|fp_arc|fp_rect)", lambda b: '(layer "F.CrtYd")' not in b)
# and no silkscreen at the body's ends (the butted ends would overlap; J5's end is near the board's edge)
def _no_end_silk(b):
    if '(layer "F.SilkS")' not in b:
        return True
    ys = [float(v) for v in _re.findall(r"\((?:start|end) [-\d.]+ ([-\d.]+)\)", b)]
    return not ys or max(abs(y) for y in ys) < 12.0
_sb = _drop_blocks(_sb, r"fp_line", _no_end_silk)
assert f'(footprint "{_s10}"' in _sb
_sb = _sb.replace(f'(footprint "{_s10}"', '(footprint "PinSocket_1x10_P2.54mm_Vertical_SMD_Butted"', 1)
_sb = _socket_h(_sb, SOCKETS_1X10[SOCKET_1X10][3])
_i = _sb.rindex(")")
_sb = _sb[:_i] + '\t(fp_rect (start -3.1 -12.68) (end 3.1 12.68) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))\n' + _sb[_i:]
with open(f"{OUT}/{LIB}.pretty/PinSocket_1x10_P2.54mm_Vertical_SMD_Butted.kicad_mod", "w") as f:
    f.write(_sb)
# stock SOD-523 / 0603 footprints without their silkscreen outline: the pogo tongue's shunt row (TVS D3-D6, R20 on
# lanes 1.45 mm apart) and the buck's R28 between J2's pin labels have no room for one; the 1x3 socket (J7) for its
# outline not to cross the pin labels above it (5V SENSE)
_fpdir = os.path.dirname(os.path.dirname(_stock))
for _lib, _name in (("Diode_SMD", "D_SOD-523"), ("Resistor_SMD", "R_0603_1608Metric"),
                     ("Connector_PinSocket_2.54mm", "PinSocket_1x03_P2.54mm_Vertical_SMD_Pin1Right")):
    _ns = open(f"{_fpdir}/{_lib}.pretty/{_name}.kicad_mod").read()
    _ns = _drop_blocks(_ns, r"(fp_line|fp_poly|fp_circle|fp_arc|fp_rect)", lambda b: '(layer "F.SilkS")' not in b)
    _ns = _ns.replace(f'(footprint "{_name}"', f'(footprint "{_name}_NoSilk"', 1)
    if _name.startswith("PinSocket_1x03"):
        _ns = _socket_h(_ns, SOCKETS_1X3[SOCKET_1X3][2])
    with open(f"{OUT}/{LIB}.pretty/{_name}_NoSilk.kicad_mod", "w") as f:
        f.write(_ns)
# J2: KiCad's 1x3 socket as it is (with its silkscreen), its model scaled to the socket's height
_j2 = open(f"{_fpdir}/Connector_PinSocket_2.54mm.pretty/PinSocket_1x03_P2.54mm_Vertical_SMD_Pin1Right.kicad_mod").read()
with open(f"{OUT}/{LIB}.pretty/PinSocket_1x03_P2.54mm_Vertical_SMD_Pin1Right.kicad_mod", "w") as f:
    f.write(_socket_h(_j2, SOCKETS_1X3[SOCKET_1X3][2]))
# JP3 (REV 2): KiCad's SolderJumper-2_P1.3mm_Bridged_Pad1.0x1.5mm with 0.9 x 0.9 mm pads (the tongue has
# no room for 1.5 mm tall ones), the same 0.4 mm gap, joined by a 0.5 mm copper strip (cut it) under a mask slot; a
# net tie, so DRC takes the strip as the jumper's own. A silkscreen frame round it and a tick at the strip (where to cut).
_jp = """(footprint "SolderJumper-2_P1.3mm_Bridged_Pad0.9x0.9mm"
\t(version 20241229)
\t(generator "gen_lib.py")
\t(layer "F.Cu")
\t(descr "SMD solder jumper, 0.9 x 0.9 mm pads, 0.4 mm gap, bridged with a copper strip (cut to open); as KiCad's SolderJumper-2_P1.3mm_Bridged_Pad1.0x1.5mm, smaller pads")
\t(tags "net tie solder jumper bridged")
\t(property "Reference" "REF**" (at 0 -1.3 0) (layer "F.SilkS") (hide yes) (effects (font (size 0.8 0.8) (thickness 0.12))))
\t(property "Value" "SolderJumper-2_P1.3mm_Bridged_Pad0.9x0.9mm" (at 0 1.3 0) (layer "F.Fab") (effects (font (size 0.5 0.5) (thickness 0.08))))
\t(attr exclude_from_pos_files exclude_from_bom allow_soldermask_bridges)
\t(net_tie_pad_groups "1, 2")
\t(fp_poly (pts (xy -0.25 -0.25) (xy 0.25 -0.25) (xy 0.25 0.25) (xy -0.25 0.25)) (stroke (width 0) (type solid)) (fill yes) (layer "F.Cu"))
\t(fp_rect (start -0.2 -0.45) (end 0.2 0.45) (stroke (width 0) (type default)) (fill yes) (layer "F.Mask"))
\t(fp_rect (start -1.4 -0.55) (end 1.4 0.55) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))
\t(fp_rect (start -1.1 -0.45) (end 1.1 0.45) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab"))
\t(fp_rect (start -1.3 -0.65) (end 1.3 0.65) (stroke (width 0.1) (type solid)) (fill no) (layer "F.SilkS"))
\t(fp_line (start 0 0.65) (end 0 1.0) (stroke (width 0.1) (type solid)) (layer "F.SilkS"))
\t(pad "1" smd rect (at -0.65 0) (size 0.9 0.9) (layers "F.Cu" "F.Mask"))
\t(pad "2" smd rect (at 0.65 0) (size 0.9 0.9) (layers "F.Cu" "F.Mask"))
)
"""
with open(f"{OUT}/{LIB}.pretty/SolderJumper-2_P1.3mm_Bridged_Pad0.9x0.9mm.kicad_mod", "w") as f:
    f.write(_jp)
# SW1 / SW2: a 5.1 x 5.1 mm SMD tactile switch, 1.5 mm tall (XKB TS-1187A-B-A-B, LCSC C318884, a JLC basic
# part), flat since REV 2 (REV 1's 7 mm TS-1109S was in the iron's way and too tall). Pads and
# courtyard as KiCad's SW_Push_1P1T_XKB_TS-1187A (1.0 x 0.75 mm pads at x +-3.0, y +-1.875). The two pads of a row
# are joined inside the switch; pressing joins the rows. Numbered here by row: 1 north, 2 south. Silkscreen: the
# body's south edge only (the Pico's pin labels end just above the north one) and the actuator. KiCad ships no
# model for it: its 6 x 6 x 4.3 mm PTS645, scaled to 5.1 x 5.1 x 1.5 mm, stands in.
_pads = "".join(
    f'\t(pad "{n}" smd rect (at {x} {y}) (size 1 0.75) (layers "F.Cu" "F.Mask" "F.Paste"))\n'
    for n, y in (("1", -1.875), ("2", 1.875)) for x in (-3.0, 3.0))
_sw = ('(footprint "SW_Push_5.1x5.1mm_H1.5mm_SMD_TS-1187A"\n\t(version 20241229)\n\t(generator "gen_lib.py")\n\t(layer "F.Cu")\n'
       '\t(descr "XKB TS-1187A-B-A-B 5.1x5.1x1.5 mm SMD tactile switch (LCSC C318884), pads as KiCad\'s SW_Push_1P1T_XKB_TS-1187A")\n\t(attr smd)\n'
       '\t(property "Reference" "REF**" (at 0 -3.8 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))\n'
       '\t(property "Value" "TS-1187A" (at 0 3.8 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))\n'
       '\t(fp_line (start -2.4 2.75) (end 2.4 2.75) (stroke (width 0.15) (type solid)) (layer "F.SilkS"))\n'
       '\t(fp_circle (center 0 0) (end 1.0 0) (stroke (width 0.15) (type solid)) (fill no) (layer "F.SilkS"))\n'
       '\t(fp_rect (start -2.55 -2.55) (end 2.55 2.55) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab"))\n'
       '\t(fp_rect (start -3.75 -2.8) (end 3.75 2.8) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))\n'
       + _pads +
       '\t(model "${KICAD10_3DMODEL_DIR}/Button_Switch_SMD.3dshapes/SW_SPST_PTS645Sx43SMTR92.step"\n'
       '\t\t(offset (xyz 0 0 0)) (scale (xyz 0.85 0.85 0.35)) (rotate (xyz 0 0 0)))\n)\n')
for _old in ("SW_Push_6x6mm_H7mm_SMD_TS-1102S", "SW_Push_4.5x4.5mm_H7mm_SMD_TS-1109S"):
    try:
        os.remove(f"{OUT}/{LIB}.pretty/{_old}.kicad_mod")
    except FileNotFoundError:
        pass
with open(f"{OUT}/{LIB}.pretty/SW_Push_5.1x5.1mm_H1.5mm_SMD_TS-1187A.kicad_mod", "w") as f:
    f.write(_sw)

# --- L1, the 3.3 V buck's inductor: SMNR4020 (4.0 x 4.0 x 2.0 mm, LCSC C135262). Pads as JLC's own
# footprint for it (IND-SMD_L4.0-W4.0, read 2026-11-23): 1.5 x 4.0 mm, centres 3.6 mm apart. No KiCad
# 4020 footprint has quite that.
_ind = ('(footprint "L_4.0x4.0_H2.0_SMNR4020" (version 20240108) (generator "jolla_gen")\n'
        '\t(layer "F.Cu")\n'
        '\t(descr "Shielded power inductor 4.0 x 4.0 x 2.0 mm, SMNR4020 (LCSC C135262), pads as JLC\'s footprint")\n'
        '\t(tags "inductor 4020 SMNR4020")\n'
        '\t(property "Reference" "REF**" (at 0 -3.1 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))\n'
        '\t(property "Value" "2.2uH" (at 0 3.1 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))\n'
        '\t(attr smd)\n'
        + "".join(f'\t(fp_line (start -0.9 {y}) (end 0.9 {y}) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))\n' for y in (-2.15, 2.15))
        + '\t(fp_rect (start -2 -2) (end 2 2) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab"))\n'
        '\t(fp_rect (start -2.8 -2.3) (end 2.8 2.3) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))\n'
        + "".join(f'\t(pad "{n}" smd roundrect (at {x} 0) (size 1.5 4.0) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.1))\n'
                  for n, x in (("1", -1.8), ("2", 1.8)))
        + '\t(model "${KICAD10_3DMODEL_DIR}/Inductor_SMD.3dshapes/L_Sunlord_SWPA4020S.step"\n'
        '\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n')
with open(f"{OUT}/{LIB}.pretty/L_4.0x4.0_H2.0_SMNR4020.kicad_mod", "w") as f:
    f.write(_ind)
print("lib ok")
