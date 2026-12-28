"""Generate the schematic (.kicad_sch) from design.py.

Every pin gets a short stub wire ending in a net label / power symbol, or a
no-connect flag. Symbols are embedded from the stock KiCad libraries plus the
project-local library written by gen_lib.py.
"""
import os, re, sys, uuid
from design import PARTS, CONN, POWER_NETS, PROJECT, LIB, LCSC, DNP

OUT = sys.argv[1]
SYMDIR = os.path.join(os.environ.get("KICAD_SHARE") or os.path.join(os.environ.get("KICAD_APP", "/Applications/KiCad/KiCad.app"), "Contents/SharedSupport"), "symbols")
NS = uuid.UUID("6f1c2a8e-0000-4000-8000-00000000a001")


def uid(*k):
    return str(uuid.uuid5(NS, "/".join(map(str, k))))


ROOT = uid("root")


def extract(libfile, name):
    s = open(libfile).read()
    m = re.search(r'\(symbol "%s"\s' % re.escape(name), s)
    i = m.start(); depth = 0
    for j in range(i, len(s)):
        c = s[j]
        if c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
            if depth == 0:
                return s[i:j + 1]
    raise ValueError(name)


def libpath(lib):
    return f"{OUT}/lib/{LIB}.kicad_sym" if lib == LIB else f"{SYMDIR}/{lib}.kicad_sym"


cache = {}


def sym(lib_id):
    if lib_id not in cache:
        lib, name = lib_id.split(":")
        blk = extract(libpath(lib), name)
        m = re.search(r'\(extends "([^"]+)"\)', blk)
        if m:   # derived symbol: embed the parent's graphics/pins under the child's name
            parent = m.group(1)
            pblk = extract(libpath(lib), parent)
            pblk = pblk.replace(f'(symbol "{parent}"', f'(symbol "{name}"', 1)
            pblk = pblk.replace(f'(symbol "{parent}_', f'(symbol "{name}_')
            for prop in ("Value", "Description", "Footprint", "Datasheet", "ki_keywords", "ki_fp_filters"):
                cm = re.search(r'\(property "%s" "([^"]*)"' % prop, blk)
                if cm:
                    pblk = re.sub(r'(\(property "%s" )"[^"]*"' % prop, lambda mm: mm.group(1) + '"' + cm.group(1).replace("\\", "\\\\") + '"', pblk, count=1)
                    if not re.search(r'\(property "%s" ' % prop, pblk):   # the child adds it (e.g. ki_fp_filters): copy its block
                        i0 = blk.index('(property "%s" ' % prop); d, j = 0, i0
                        while True:
                            d += {"(": 1, ")": -1}.get(blk[j], 0); j += 1
                            if d == 0:
                                break
                        k = pblk.index(f'(symbol "{name}_')
                        pblk = pblk[:k] + blk[i0:j] + "\n\t\t" + pblk[k:]
            blk = pblk
        cache[lib_id] = blk
    return cache[lib_id]


def pins_of(lib_id):
    blk = sym(lib_id)
    out = {}
    for m in re.finditer(r'\(pin\s+(\w+)\s+\w+\s+\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\)[\s\S]*?\(number "([^"]+)"', blk):
        out.setdefault(m.group(5), []).append((float(m.group(2)), float(m.group(3)), int(float(m.group(4)))))
    return out


def embed(lib_id):
    blk = sym(lib_id)
    name = lib_id.split(":")[1]
    return blk.replace(f'(symbol "{name}"', f'(symbol "{lib_id}"', 1)


# ---------------------------------------------------------------- placement (A3, mm)
G = 2.54
def g(v):  # snap to 1.27 grid
    return round(v / 1.27) * 1.27

PLACE = {
    # phone interface (left)
    "J10": (45.72, 71.12), "R20": (63.5, 101.6), "R30": (50.8, 127.0), "R22": (76.2, 101.6), "R21": (88.9, 71.12), "U8": (106.68, 96.52), "C9": (127.0, 68.58), "R26": (119.38, 116.84),
    # Raspberry Pi Pico 2 (castellated, hand-soldered) and its VSYS diode
    "U1": (165.1, 127.0), "D1": (127.0, 205.74),
    # pogo-line ESD, one TVS per line (D3 INT, D4 SDA, D5 SCL, D6 +5V)
    "D3": (88.9, 119.38), "D4": (88.9, 129.54), "D5": (88.9, 139.7), "D6": (88.9, 149.86),
    "R23": (114.3, 172.72), "R24": (127.0, 172.72),
    "U6": (63.5, 236.22), "C5": (45.72, 241.3), "U5": (114.3, 236.22), "C6": (139.7, 241.3),
    "J1": (243.84, 99.06), "J3": (243.84, 129.54), "J5": (299.72, 114.3), "J6": (299.72, 147.32), "J2": (243.84, 157.48), "J4": (40.64, 104.14), "J7": (243.84, 76.2),
    "JP1": (205.74, 63.5), "JP2": (205.74, 76.2), "JP4": (205.74, 88.9), "JP5": (205.74, 101.6), "JP3": (50.8, 147.32),
    "SW1": (177.8, 236.22), "SW2": (177.8, 256.54), "C11": (157.48, 236.22), "C10": (147.32, 247.65), "R25": (198.12, 236.22), "D2": (213.36, 236.22),
    # the 3.3 V buck for J2 (U7, from VSYS)
    "C7": (256.54, 228.6), "U7": (276.86, 226.06), "L1": (299.72, 220.98), "R28": (317.5, 231.14), "R29": (332.74, 231.14), "C8": (350.52, 231.14),
}
tps = sorted([r for r in PARTS if r.startswith("TP")], key=lambda r: int(r[2:]))
for i, r in enumerate(tps):
    PLACE[r] = (243.84 + (i % 6) * 22.86, 205.74 + (i // 6) * 22.86)
for i, r in enumerate(["H1", "H2", "H3"]):
    pass

# fields beside the body where the default spot (above it) holds a pin's label: (ref offset, value offset, justify)
FIELD_AT = {"U5": ((-8.89, -1.27), (-8.89, 1.27), "(justify right)")}

# D2 is drawn vertically (rotation 90 -> anode up) to read like the MikroE schematic
ROT = {"D2": 90}


def xform(px, py, rot):
    # library coords (y up) -> rotated -> schematic offset (y down)
    import math
    a = math.radians(rot)
    x = px * math.cos(a) - py * math.sin(a)
    y = px * math.sin(a) + py * math.cos(a)
    return x, -y


def outward(ang, rot):
    import math
    a = math.radians(ang + 180 + rot)
    return round(math.cos(a)), -round(math.sin(a))


items = []
seen_ends = set()
pwr_n = [0]


def wire(a, b):
    items.append(f'  (wire (pts (xy {a[0]:.2f} {a[1]:.2f}) (xy {b[0]:.2f} {b[1]:.2f})) (stroke (width 0) (type default)) (uuid "{uid("w", a, b)}"))')


def label(net, at, d):
    ang = {(1, 0): 0, (-1, 0): 180, (0, -1): 90, (0, 1): 270}[d]
    just = "left" if ang in (0, 90) else "right"
    items.append(f'  (label "{net}" (at {at[0]:.2f} {at[1]:.2f} {ang}) (fields_autoplaced yes) (effects (font (size 1.27 1.27)) (justify {just})) (uuid "{uid("l", net, at)}"))')


def power(net, at, d):
    lib_id = POWER_NETS[net]
    # GND body points down (+y sch) at rot 0, +5V body points up at rot 0
    if net == "GND":
        rot = {(0, 1): 0, (0, -1): 180, (1, 0): 90, (-1, 0): 270}[d]
    else:
        rot = {(0, -1): 0, (0, 1): 180, (1, 0): 270, (-1, 0): 90}[d]
    if d[1]:
        vx, vy, vang = at[0], at[1] + 3.81 * d[1], 0
    else:   # sideways symbol: keep the value horizontal (field angles are relative to the symbol)
        vx, vy, vang = at[0] + d[0] * (3.3 + textw(net) / 2), at[1], 90
    pwr_n[0] += 1
    ref = f"#PWR{pwr_n[0]:03d}"
    u = uid("pwr", ref)
    items.append(f'''  (symbol (lib_id "{lib_id}") (at {at[0]:.2f} {at[1]:.2f} {rot}) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid "{u}")
    (property "Reference" "{ref}" (at {at[0]:.2f} {at[1]:.2f} 0) (effects (font (size 1.27 1.27)) hide))
    (property "Value" "{net}" (at {vx:.2f} {vy:.2f} {vang}) (effects (font (size 1.27 1.27))))
    (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (pin "1" (uuid "{uid("pp", ref)}"))
    (instances (project "{PROJECT}" (path "/{ROOT}" (reference "{ref}") (unit 1))))
  )''')


def textw(t):   # approximate width of 1.27 mm text
    return 1.2 * len(t)


def junction(at):
    items.append(f'  (junction (at {at[0]:.2f} {at[1]:.2f}) (diameter 0) (color 0 0 0 0) (uuid "{uid("j", at)}"))')


def noconnect(at):
    items.append(f'  (no_connect (at {at[0]:.2f} {at[1]:.2f}) (uuid "{uid("nc", at)}"))')


def place(ref):
    lib_id, value, fp, extra = PARTS[ref]
    assert ref in PLACE, f"{ref}: give it a place on the schematic sheet (PLACE in gen_sch.py)"
    X, Y = PLACE[ref]
    rot = ROT.get(ref, 0)
    u = uid("sym", ref)
    pins = pins_of(lib_id)
    pinlines = "".join(f'\n    (pin "{n}" (uuid "{uid("pin", ref, n)}"))' for n in pins)
    props = ""
    # the JLC/LCSC part number on the symbol itself, so a plain KiCad BOM export (or the Fabrication
    # Toolkit) gives the right numbers directly (field name as in JLC's KiCad guide)
    for k, v in ({**extra, "LCSC Part #": LCSC[ref]} if ref in LCSC else extra).items():
        props += f'\n    (property "{k}" "{v}" (at {X:.2f} {Y:.2f} 0) (effects (font (size 1.27 1.27)) hide))'
    small = lib_id.startswith("Device:")
    fang = 0
    if rot in (90, 270):   # field angles are relative to the symbol: 90 keeps them horizontal
        fang = 90; just = ""
        rpos = (X + 3.81 + textw(ref) / 2, Y - 1.27); vpos = (X + 3.81 + textw(value) / 2, Y + 1.27)
    elif "Crystal" in lib_id:   # clear of the side pins' labels and the top GND pin
        rpos = (X - 2.54, Y - 6.35); vpos = (X - 2.54, Y - 3.81); just = "(justify right)"
    elif ref in FIELD_AT:
        (rdx, rdy), (vdx, vdy), just = FIELD_AT[ref]
        rpos = (X + rdx, Y + rdy); vpos = (X + vdx, Y + vdy)
    elif lib_id.startswith("Device:D"):
        rpos = (X, Y - 2.54); vpos = (X, Y + 2.54); just = ""
    elif small:
        rpos = (X + 2.54, Y - 1.27); vpos = (X + 2.54, Y + 1.27); just = "(justify left)"
    elif lib_id.startswith("Connector:TestPoint"):
        rpos = (X + 1.905, Y - 4.445); vpos = (X + 1.905, Y - 1.905); just = "(justify left)"   # beside the pad circle
    elif lib_id.startswith("Connector_Generic"):
        top = max(py for plist in pins.values() for (_, py, _) in plist)
        rpos = (X + 1.27, Y - top - 6.35); vpos = (X + 1.27, Y - top - 3.81); just = ""
    elif lib_id.startswith("Mechanical"):
        rpos = (X, Y - 3.81); vpos = (X, Y + 3.81); just = ""
    else:
        top = max(py for plist in pins.values() for (_, py, _) in plist) + 6.35
        rpos = (X, Y - top); vpos = (X, Y - top + 2.54); just = ""
        if any(ang == 270 for plist in pins.values() for (_, _, ang) in plist) and any(ang == 0 for plist in pins.values() for (_, _, ang) in plist):
            # pins on the top edge (supplies): fields below the body, at its left corner
            left = min(px for plist in pins.values() for (px, _, ang) in plist if ang == 0) + 2.54
            bottom = -min(py for plist in pins.values() for (_, py, _) in plist)
            rpos = (X + left + 1.27, Y + bottom); vpos = (X + left + 1.27, Y + bottom + 2.54); just = "(justify left)"
    in_bom = "no" if ref.startswith(("TP", "H", "J10", "J4", "JP")) else "yes"
    items.append(f'''  (symbol (lib_id "{lib_id}") (at {X:.2f} {Y:.2f} {rot}) (unit 1) (exclude_from_sim no) (in_bom {in_bom}) (on_board yes) (dnp {"yes" if ref in DNP else "no"}) (fields_autoplaced yes) (uuid "{u}")
    (property "Reference" "{ref}" (at {rpos[0]:.2f} {rpos[1]:.2f} {fang}) (effects (font (size 1.27 1.27)) {just}))
    (property "Value" "{value}" (at {vpos[0]:.2f} {vpos[1]:.2f} {fang}) (effects (font (size 1.27 1.27)) {just}))
    (property "Footprint" "{fp}" (at {X:.2f} {Y:.2f} 0) (effects (font (size 1.27 1.27)) hide))
    (property "Datasheet" "" (at {X:.2f} {Y:.2f} 0) (effects (font (size 1.27 1.27)) hide)){props}{pinlines}
    (instances (project "{PROJECT}" (path "/{ROOT}" (reference "{ref}") (unit 1))))
  )''')
    conn = CONN[ref]
    ends = []
    for n, plist in pins.items():
        for (px, py, ang) in plist:
            ox, oy = xform(px, py, rot)
            end = (round(X + ox, 2), round(Y + oy, 2))
            key = (ref, end)
            if key in seen_ends:
                continue  # stacked pins share one endpoint
            seen_ends.add(key)
            ends.append((end, outward(ang, rot), conn.get(n)))
    done = set()
    # neighbouring pins on a top/bottom edge with the same supply net are joined by a short
    # bus with one power symbol (side-by-side symbols' values would overlap)
    sides = {}
    for j, (end, d, net) in enumerate(ends):
        if d[0] == 0:
            sides.setdefault((d, end[1]), []).append(j)
    for (d, y), js in sides.items():
        js.sort(key=lambda j: ends[j][0][0])
        k = 0
        while k < len(js):
            net = ends[js[k]][2]
            e = k
            while e + 1 < len(js) and ends[js[e + 1]][2] == net:
                e += 1
            if net in POWER_NETS and e > k:
                run = js[k:e + 1]
                xs = [ends[j][0][0] for j in run]
                sy = round(y + d[1] * 2.54, 2)
                for j in run:
                    wire(ends[j][0], (ends[j][0][0], sy)); done.add(j)
                for a, b in zip(xs, xs[1:]):
                    wire((a, sy), (b, sy))
                for xx in xs[1:-1]:
                    junction((xx, sy))
                others = [ends[j][0][0] for j in js if j not in run]
                mid = (xs[0] + xs[-1]) / 2
                best = max(xs, key=lambda xx: (min([abs(xx - o) for o in others] or [99]), -abs(xx - mid)))
                power(net, (best, sy), d)
            k = e + 1
    for j, (end, d, net) in enumerate(ends):
        if j in done:
            continue
        if net is None:
            noconnect(end)
            continue
        stub = (end[0] + d[0] * 2.54, end[1] + d[1] * 2.54)
        wire(end, stub)
        if net in POWER_NETS:
            power(net, stub, d)
        else:
            label(net, stub, d)
    return u


sym_uuids = {r: place(r) for r in PARTS}

# PWR_FLAGs: these nets are supplied through passive pins (pogo pads, the VSYS diode, the buck's inductor L1)
FLAGS = [("+5V", (35.56, 48.26)), ("GND", (48.26, 48.26)), ("VSYS", (60.96, 48.26)), ("+3V3", (73.66, 48.26))]
for net, (fx, fy) in FLAGS:
    ref = f"#FLG0{FLAGS.index((net, (fx, fy))) + 1}"
    u = uid("flg", ref)
    items.append(f'''  (symbol (lib_id "power:PWR_FLAG") (at {fx:.2f} {fy:.2f} 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid "{u}")
    (property "Reference" "{ref}" (at {fx:.2f} {fy - 5:.2f} 0) (effects (font (size 1.27 1.27)) hide))
    (property "Value" "PWR_FLAG" (at {fx:.2f} {fy - 3.81:.2f} 0) (effects (font (size 1.27 1.27))))
    (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (pin "1" (uuid "{uid("flgp", ref)}"))
    (instances (project "{PROJECT}" (path "/{ROOT}" (reference "{ref}") (unit 1))))
  )''')
    stub = (fx, fy + 2.54)
    wire((fx, fy), stub)
    if net in POWER_NETS:
        power(net, stub, (0, 1))
    else:
        label(net, stub, (0, 1))

notes = [
    (25.4, 22.86, "The Other Half devkit for the Jolla Phone (2026) - JP2601 TOH interface.  Host: Raspberry Pi Pico 2 (RP2350A), castellated.\n"
                  "U1 = Raspberry Pi Pico 2: placed by JLC in the with-pico2 kit, soldered by hand in the without-pico2 one. D1 feeds VSYS from +5V,\n"
                  "so the Pico's own USB (VBUS -> VSYS) can't drive the phone's 5 V pin."),
    (25.4, 264.16, "Phone interface (JP2601 spec): pogo 7 = 5 V out (1 A software limit, 2 A hardware: the board carries 2 A) powers everything; pogo 1 (charging input, power into the phone) to J4 for experiments.\n"
                   "I2C is 3.3 V, the phone is the controller: NO pull-ups on the TOH.\n"
                   "TOH memory: U5, a 24C16 EEPROM at 0x50-0x57 (8-bit addressed, 256-byte blocks) -> ID resistor 10 k 1 %; the Pico's own target is at 0x58.\n"
                   "INT (REV 2): R22 2.7k to GND holds it low (the spec's default, and how the phone sees the TOH attach). U8 (74LVC1G126, on U6's 3.3 V, the phone's 5 V only) drives it to 1.65 V through R21 2.7k\nonly while GP19 is high (U8's enable and input); R26 4.7k holds the enable low: off unpowered, at power-up, and with the Pico absent, unflashed or unpowered.\n"
                   "D3-D6 (ESD5Z5.0, one TVS per line, cathode on the line) clamp the exposed pogo lines INT/SDA/SCL/+5V, right above the pogo pads.\n"
                   "All parts are on the top side; the TVS diodes and R20 sit on the pogo tongue, right above the pogo pads (R30: an 0805 spare in parallel with R20, not fitted)."),
    (228.6, 22.86, "Phone I2C on I2C0: GP20 = SDA, GP21 = SCL (0x50: TOH memory U5);\n"
                   "pull-ups on the phone only. INT on GP19 (high = assert, through U8), phone 5 V sense on GP28.\n"
                   "Headers carry GP0-GP15; GP17, GP22, GP26, GP27 are free pads."),
    (228.6, 175.26, "SWD on J1: Raspberry Pi's 3-pin JST debug connector (as on the Pico H).\n"
                    "BOOTSEL and USB are on the Pico; SW2 resets it (RUN).\n"
                    "J2: 3V3 / GND / VSYS, in line with the Pico's north pad row. 3V3 is U7, a buck from VSYS: up to 1 A, also\n"
                    "without a Pico (not the Pico's 3V3(OUT)). VSYS: the phone's 5 V after D1, or USB.\n"
                    "J3: Qwiic (GND, 3V3, SDA, SCL) on the phone's bus at the west edge.\n"
                    "J5 / J6: female headers on the Pico's pins 1-10 / 11-20. SW1 (GP16) and D2 (GP18): the board's button and LED."),
]
for (x, y, t) in notes:
    t = t.replace('"', "'").replace("\n", "\\n")
    items.append(f'  (text "{t}" (exclude_from_sim no) (at {x} {y} 0) (effects (font (size 1.524 1.524)) (justify left top)) (uuid "{uid("txt", x, y)}"))')

libs = sorted({p[0] for p in PARTS.values()} | set(POWER_NETS.values()) | {"power:PWR_FLAG"})
lib_symbols = "\n".join(embed(l) for l in libs)

sch = f'''(kicad_sch (version 20231120) (generator "eeschema") (generator_version "8.0")
  (uuid "{ROOT}")
  (paper "A3")
  (title_block
    (title "The Other Half devkit (Pico 2)")
    (date "2026-11-15")
    (rev "PICO-DEV2-2")
    (company "Jolla")
    (comment 1 "host = Raspberry Pi Pico 2 module (castellated)")
  )
  (lib_symbols
{lib_symbols}
  )
{chr(10).join(items)}
  (sheet_instances (path "/" (page "1")))
)
'''
open(f"{OUT}/{PROJECT}.kicad_sch", "w").write(sch)

import json
import os; json.dump(sym_uuids, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sym_uuids.json"), "w"), indent=1)
print("sch ok", len(items), "items")
