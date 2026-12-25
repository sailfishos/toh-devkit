"""Build the TOH board with KiCad's pcbnew API.

- Outline / keep-outs from the JP2601 TOH constraints (the phone's back, side buttons, privacy switch,
  bottom antennas and screw inserts).
- The board stays clear of the bottom of the phone (antennas) except for a narrow tongue down
  to the pogo pads (bare of GND pour) and the bottom-right screw lobe.
- Pogo pads on B.Cu (phone side). Every part is on the top side (single-sided assembly);
  the pogo-line ESD (one TVS per line), the ID / INT parts and the TOH memory sit on the tongue, all laid by hand.
- A Raspberry Pi Pico 2 soldered flat by its castellated edge, upright in the left column.
Routing of everything else: Freerouting (route.py); pours + stitching: zones.py.

Board coordinates = TOH coordinates (phone seen from behind, origin top-left) + (OX, OY).
"""
import json, math, os, re, sys
import pcbnew
from pcbnew import VECTOR2I, FromMM as MM

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from design import PARTS, CONN, PROJECT, LIB, LCSC, SOCKETS_1X10, SOCKET_1X10, DNP

OUT = sys.argv[1]
NETFILE = sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
STOCK = os.path.join(os.environ.get("KICAD_SHARE") or os.path.join(os.environ.get("KICAD_APP", "/Applications/KiCad/KiCad.app"), "Contents/SharedSupport"), "footprints")
SYMU = json.load(open(os.path.join(HERE, "sym_uuids.json")))

OX, OY = 100.0, 100.0
SILK_W = 0.15                     # silkscreen stroke: JLCPCB's minimum line width
SILK_H = 1.0                      # silkscreen text height: JLCPCB's recommended minimum
def T(x, y):                      # TOH coords -> board coords
    return (OX + x, OY + y)

# ---------------------------------------------------------------- TOH constraints (mm, TOH coords)
PHONE_W, PHONE_H = 74.0, 157.0
EDGE_KEEP = 3.0
SCREWS = [(4.05, 11.45), (57.50, 11.00), (7.50, 133.45), (70.45, 148.90)]
POGO_PIN1 = (74.0 - 19.80, 157.0 - 8.45)
POCKET = (36.96, 143.6, 48.34, 146.2)          # phone-side pocket (unused: no back-side parts)
CAMERA = (5.75, 5.2, 23.75, 40.2)
SENSOR = (29.25, 22.65, 2.5)
CLIPS_MID = [(52.7, 41.5, 58.7, 45.5), (33.4, 143.7, 36.1, 148.0)]   # middle clips: both off the board now
# The board keeps away from the antennas along the bottom of the phone. The phone's side-wall recesses, from Jolla's TOH model
# (github.com/sailfishos/toh-designs, jolla/toh-3d-model.step), in TOH coordinates:
SWITCH_Y = (56.5, 76.5)                         # right edge: privacy switch
BUTTONS_Y = (33.0, 80.0)                        # left edge: power + volume
# The main board's bottom edge (SOCKET is only a reference point for it)
SOCKET = (PHONE_W - EDGE_KEEP - 14.1, 106.0)
BOT_Y = SOCKET[1] + 28.9 + 0.6                  # main board's bottom edge
# The pogo tongue below the main board: x TONGUE[0] .. TONGUE[1] down to the board's bottom, and wider to
# the east (to TONGUE_E) down to TONGUE_EY, above the screw lobe. Widened 2026-11-23 (was x 51.0 .. 65.9), narrowed on the west 2026-11-24
# for a hand layout with straight pad entries; still no GND pour on it.
TONGUE = (50.2, POGO_PIN1[0] + 8.7 + 3.0)        # back to about its original width; 1.5 mm wider
                                                  # on the west in REV 2 (was 51.7) for the INT group to make room for JP3
TONGUE_E, TONGUE_EY = 66.7, 147.0                 # narrowed 2026-11-24: about the original x 51-66
# the board's top edge is straight, just north of TH2. The optional cover's hold-down rib presses on the
# strip along it (mech/cover.py RIB).
# The Pico and everything round it sit SHIFT mm north of the original layout (the top edge with it), freeing a band
# south of the Pico for the board's button and LED; the bottom edge and the pogo tongue stay.
SHIFT = 8.0
# The top header (J5 / J6) sits north of the Pico's pin labels, off its pads, so
# the Pico can be soldered after the headers; the board grew HDR_GROW north for it
HDR_UP = 1.3                                    # REV 2 (review, 2026-12-09): the header row and its labels 1.3 mm further north, for
                                                # J6's one-pitch jogs below the labels (one 2.54 grid across J2 / J6 / J5, see YHDR)
HDR_GROW = 2.3 + HDR_UP
TOP = 94.5 - SHIFT - HDR_GROW
# Pico 2 (castellated, 21 x 51 mm), lying along the board's bottom with its USB end at the right edge
# (pins 1-20 along its top side, 21-40 along its bottom
# side, pin 1 at the USB end). The receptacle overhangs the right edge, so a cable plugs in through a
# slot in the cover's side wall with the TOH on the phone. The pogo tongue is right below its east
# half: the phone lines are short.
# Laid out for clumsy hand soldering: its pads reach 2.0 mm past each long side (gen_lib.py), and a
# 3 mm soldering zone beyond every pad's outer end holds no part, via or silkscreen (rule areas below;
# tracks entering the pads and the GND pour only). Its USB end is 0.1 mm inside the right edge; the
# bottom zone ends just above the tongue's vias.
PICO_AT = (PHONE_W - EDGE_KEEP - 25.6, 117.5 - SHIFT)
PICO_ROT = 270                                   # USB end east
PAD_OUT, PAD_IN = 12.5, 8.09                    # the Pico pads' outer / inner ends, from its long axis
PAD_OUT_N = 12.5                                # the north row's (pins 1-20) outer ends: as the south row's (gen_lib.py PICO_PAD_L)
SOLDER_ZONE = 3.0                               # free room beyond the pads' outer ends
ZX = (PICO_AT[0] - 24.13 - 0.8 - SOLDER_ZONE, PHONE_W - EDGE_KEEP)   # both zones, x (TOH)
ZT = (PICO_AT[1] - PAD_OUT_N - SOLDER_ZONE, PICO_AT[1] - PAD_IN)      # top soldering zone, y
ZB = (PICO_AT[1] + PAD_IN, PICO_AT[1] + PAD_OUT + SOLDER_ZONE)        # bottom soldering zone, y

# ---------------------------------------------------------------- placement (TOH coords, rot, side)
SW_DY = 3.05                                    # SW1 / SW2 centre past the bottom soldering zone: the flat TS-1187A's
                                                # courtyard (+-2.8) 0.2 mm taller than the TS-1109S's, which sat at 2.85
SW_PAD = (3.0, 1.875, 0.5, 0.375)               # the switch's pad centres (x, y) and half sizes (gen_lib.py)
POS = {
    "J10": (POGO_PIN1[0], POGO_PIN1[1], 0, "F"),    # footprint itself carries B.Cu pads
    # the tongue's parts: placed (and turned) by the tongue section below
    **{r: (POGO_PIN1[0], 140.0, 0, "F") for r in ("U8", "C9", "R20", "R30", "R21", "R22", "D3", "D4", "D5", "D6",
                                                   "U5", "U6", "C5", "C6", "JP3")},
    "U1": (*PICO_AT, PICO_ROT, "F"),
    # D1 (+5V -> VSYS) below the bottom soldering zone, between the tongue's 5 V via and the right
    # edge (placed by _put below)
    "D1": (67.0, 134.3, 0, "F"),
    # SWD pads (J1) level with the Pico's debug pads in the corner west of it, labels to their west;
    # the power header (J2: 3V3, GND, VSYS) in line with the Pico's top pad row, on its grid, one empty
    # position past pin 20 (placed below)
    "J1": (13.2, PICO_AT[1], 0, "F"),                  # JST SWD socket (placed below)
    "J2": (10.0, 107.0, 0, "F"),
    # the Qwiic connector (J3) at the west edge south-west of the Pico, below J1, and the female
    # header on the Pico's north pads (J5), in line with J2 (all placed below)
    "J3": (6.0, 119.0, 0, "F"),
    "J5": (69.53, 105.0, 0, "F"), "J6": (44.13, 105.0, 0, "F"),
    # phone 5 V sense divider, south of the Pico's pins 37 / 38 by the tongue's 5 V via (placed below)
    "R23": (64.0, 132.0, 0, "F"), "R24": (62.4, 132.0, 0, "F"),
    # the TOH memory on the pogo tongue, F.Cu over the pogo pads (B.Cu) and below the INT loop: regulator
    # (U6) with its input cap (C5, beside the cover's east post), the EEPROM (U5) with its supply cap (C6)
    # charge-input pads (J4: GND, CHG_IN) on the pogo tongue, below the INT loop, near its bottom edge
    "J4": (POGO_PIN1[0] + 0.1, 152.75, 0, "F"),     # origin = pad 1 (GND); under the pogo pads' bottom row
    # the cover's button (SW1, GP16) and light (D2 + R25, GP18) in the band south of the Pico, right below
    # pins 21 / 24, under windows in the cover's plate (mech/cover.py). SW1: GP16's pads north, GND's south.
    "SW1": (PICO_AT[0] - 24.13 + 1.27, PICO_AT[1] + PAD_OUT + SOLDER_ZONE + SW_DY, 0, "F"),
    # the Pico's reset (SW2: RUN to GND) right below pin 30, east of the SDA / SCL / INT legs, above the
    # phone-bus rows; through a window in the cover too
    "SW2": (PICO_AT[0] - 24.13 + 9 * 2.54 - 1.63, PICO_AT[1] + PAD_OUT + SOLDER_ZONE + SW_DY, 0, "F"),   # 1.63 west: its courtyard clear of J7's
    "J7": (50.0, 128.0, 0, "F"),                                     # GP26 / GP27 / GND south of the Pico (placed below)
    "JP1": (64.3, 129.0, 0, "F"), "JP2": (59.0, 128.6, 0, "F"),     # SDA / SCL onto GP26 / GP27 (placed below)
    "JP4": (13.6, 121.5, 0, "F"), "JP5": (12.9, 124.2, 0, "F"),     # REV 2: the Qwiic port's SCL / SDA onto the phone's bus (placed below)
    "C10": (40.0, 128.0, 0, "F"), "C11": (27.0, 128.0, 0, "F"),   # across SW2 / SW1 (placed by _put below)
    "D2": (50.0, 129.0, 0, "F"), "R25": (50.0, 127.0, 0, "F"), "R26": (32.0, 127.0, 0, "F"),   # turned and placed by _put below
    # the 3.3 V buck for J2 (U7, L1, C7, C8, R28, R29): rough spots for now
    "U7": (8.0, 98.0, 0, "F"), "L1": (6.5, 92.0, 90, "F"), "C7": (11.0, 98.0, 90, "F"), "C8": (10.5, 92.0, 90, "F"),
    "R28": (9.5, 101.5, 0, "F"), "R29": (9.5, 103.0, 0, "F"),
}
# Signal order follows the board: pogo pads --I2C--> Pico 2; power pogo 5 V -> D1 -> the Pico's VSYS.
REF_AT = {}
REF_FAB = {"D1", "J7", "JP1", "JP2", "SW1", "SW2", "C10", "C11", "D2", "R25", "U1", "J1", "J2", "J3", "J4", "J5", "J6", "U5", "U6", "C5", "C6", "U8", "C9", "R20", "R30", "JP3", "R21", "R22",
           "R23", "R24", "R26", "D3", "D4", "D5", "D6", "U7", "L1", "C7", "C8", "R28", "R29", "TP1", "TP2"}   # R23 / R24: in the soldering zone, no room for references                      # U1: its "PICO 2" outline text says it; J1 / J2: their pad labels

# test-pad labels sit above their pad (the 5 V feed comes up from below)
TP_LABEL_AT = {"+5V": (0, -1.6, False), "GND": (0, -1.75, False),
               "QW_SCL": (-0.9, -1.95, True), "QW_SDA": (-0.9, 2.0, True),
               "+3V3": (0, 1.85, False)}      # the Qwiic port's 3V3 pad: its label below (GND's above, the default for GND)   # the Qwiic test pads: SCL's label above, SDA's below
REF_VERT = set()
TP_LABEL = {"+5V": "5V", "GND": "GND", "+3V3": "3V3", "QW_SCL": "SCL", "QW_SDA": "SDA"}   # the Qwiic test pads (review: drop the "QW")
tps = sorted([r for r in PARTS if r.startswith("TP")], key=lambda r: int(r[2:]))
# the Qwiic test pads (REV 2) on SCL's / SDA's runs east of J3 (laid out with J3 below)
TP_AT = {"QW_SCL": [(11.0, 121.5)], "QW_SDA": [(10.0, 124.2)],
         "+3V3": [(4.75, 112.3)], "GND": [(4.75, 109.0)]}   # 3V3 / GND by the Qwiic port, west of its 3V3 drop (review, REV 2)
for r in tps:
    POS[r] = (*TP_AT[CONN[r]["1"]].pop(0), 0, "F")

# ---------------------------------------------------------------- board
# NewBoard writes an empty file at once: build in .work, and replace the real board (and its rules)
# only at the end, once every check has passed, so a failed run leaves the routed board alone.
_WORK = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".work"); os.makedirs(_WORK, exist_ok=True)
board = pcbnew.NewBoard(f"{_WORK}/new_board.kicad_pcb")
board.SetCopperLayerCount(2)
ds = board.GetDesignSettings()
ds.SetBoardThickness(MM(1.6))   # as ordered: 1.6 mm FR-4, ENIG
ds.m_TrackMinWidth = MM(0.1)          # Freerouting necks tracks down at fine-pitch pads
ds.m_MinClearance = MM(0.12)          # netclasses enforce 0.15; RPi's C6 (+3V3) pad has a 0.125 local override
ds.m_CopperEdgeClearance = MM(0.3)
ds.m_MinThroughDrill = MM(0.25)
# JLCPCB's 2-layer, 1 oz capabilities (jlcpcb.com/capabilities/pcb-capabilities, 2026-10-21) where they
# are stricter than KiCad's defaults; everything else above is already at or past JLC's figure
# (track 0.10, spacing 0.10, copper to routed edge 0.2, via hole to track 0.2, via hole to hole 0.2)
ds.m_MinSilkTextHeight = MM(1.0)       # JLC min text height 1.0 mm
ds.m_MinSilkTextThickness = MM(0.15)   # JLC min silkscreen line 0.15 mm
ds.m_SilkClearance = MM(0.15)          # JLC silkscreen to pad 0.15 mm
ds.m_SolderMaskMinWidth = MM(0.10)     # JLC solder mask bridge 0.10 mm (green, 1 oz)
ds.m_HoleClearance = MM(0.25)          # JLC via hole to track 0.2 mm
ds.m_HoleToHoleMin = MM(0.25)          # JLC via hole to hole 0.2 mm
# JLC's SMD pad to pad clearance (different nets), 0.15 mm, as a custom DRC rule
open(f"{_WORK}/new_board.kicad_dru", "w").write("""(version 1)
# JLCPCB 2-layer, 1 oz capabilities (jlcpcb.com/capabilities/pcb-capabilities, 2026-10-21); generated by gen_pcb.py
(rule "JLC SMD pad to pad, different nets"
  (constraint clearance (min 0.15mm))
  (condition "A.Type == 'Pad' && B.Type == 'Pad' && A.Net != B.Net"))
# silkscreen near the board edge (JLC gives no figure; 0.5 mm keeps it clear of the cut)
(rule "silkscreen to board edge"
  (layer "?.Silkscreen")
  (constraint silk_clearance (min 0.5mm))
  (condition "B.Layer == 'Edge.Cuts'"))
# the exception: the pogo pads' names on the back. Below the bottom row the tongue has 1.5 mm; a 1.0 mm name (1.15 mm of ink, JLC's
# minimum text height) with 0.15 mm to the pad leaves 0.2 mm to the edge. Later rules win, so this one overrides the one above.
(rule "pogo pad names to board edge"
  (layer "B.Silkscreen")
  (constraint silk_clearance (min 0.2mm))
  (condition "A.Type == 'Text' && B.Layer == 'Edge.Cuts'"))
""")

padnet = {}
txt = open(NETFILE).read()
for m in re.finditer(r'\(net\s+\(code "?\d+"?\)\s+\(name "([^"]+)"\)([\s\S]*?)\)\s*(?=\(net\s|\)\s*\)\s*$)', txt):
    for r, pnum in re.findall(r'\(node\s+\(ref "([^"]+)"\)\s+\(pin "([^"]+)"\)', m.group(2)):
        padnet[(r, pnum)] = m.group(1)
nets = {}
for n in sorted(set(padnet.values())):
    ni = pcbnew.NETINFO_ITEM(board, n); board.Add(ni); nets[n] = ni
for ref, pins in CONN.items():
    for pnum, n in pins.items():
        assert padnet[(ref, pnum)].lstrip("/") == n, (ref, pnum, n, padnet.get((ref, pnum)))


# KiCad's stock QFN-24 EP3.25 footprint references a 3D model that KiCad doesn't ship;
# the EP3.2 model has the same 5x5 mm body
MODEL_FIX = {"QFN-24-1EP_5x5mm_P0.65mm_EP3.25x3.25mm.step": "QFN-24-1EP_5x5mm_P0.65mm_EP3.2x3.2mm.step"}


def fix_models(fp):
    for i in range(len(fp.Models())):
        m = fp.Models()[i]
        for bad, good in MODEL_FIX.items():
            if m.m_Filename.endswith(bad):
                nm = pcbnew.FP_3DMODEL(); nm.m_Filename = m.m_Filename.replace(bad, good)
                nm.m_Offset, nm.m_Rotation, nm.m_Scale = m.m_Offset, m.m_Rotation, m.m_Scale
                fp.Models()[i] = nm


def load_fp(fpid):
    lib, name = fpid.split(":")
    path = f"{OUT}/lib/{lib}.pretty" if lib == LIB else f"{STOCK}/{lib}.pretty"
    fp = pcbnew.FootprintLoad(path, name)
    assert fp is not None, fpid
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    fix_models(fp)
    for g in fp.GraphicalItems():                  # stock outlines are 0.12 mm; JLC prints >= 0.15 mm
        if g.GetClass() != "PCB_TEXT" and g.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) and MM(0.05) < g.GetWidth() < MM(SILK_W):
            g.SetWidth(MM(SILK_W))
    return fp


def finish_fp(fp, ref):
    lib_id, value, fpid, extra = PARTS[ref]
    fp.SetReference(ref); fp.SetValue(value)
    if ref in DNP: fp.SetDNP(True)                  # the unfitted parts (R30): KiCad's "do not populate", so they stay out of BOMs, placement files and renders
    for k, v in ({**extra, "LCSC Part #": LCSC[ref]} if ref in LCSC else extra).items():   # as on the symbol
        fp.SetField(k, v); f = fp.GetField(k); f.SetVisible(False); f.SetLayer(pcbnew.F_Fab)
    fp.SetPath(pcbnew.KIID_PATH("/" + SYMU[ref])); fp.SetSheetname("/"); fp.SetSheetfile(f"{PROJECT}.kicad_sch")
    for pad in fp.Pads():
        n = padnet.get((ref, pad.GetNumber()))
        if n:
            pad.SetNet(nets[n])
    fp.Value().SetVisible(False)
    fp.GetField("Datasheet").SetText("")          # schematic symbols carry no datasheet field
    fp.GetField("Description").SetText("")
    if ref == "J10" or ref.startswith("TP"):
        fp.SetExcludedFromBOM(True)


# ---------------------------------------------------------------- helpers
def _pad(ref, num):
    return [q for q in board.FindFootprintByReference(ref).Pads() if q.GetNumber() == num][0]


def _trk(net, pts, w=0.15, layer=pcbnew.F_Cu):
    for a_, b_ in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(VECTOR2I(MM(a_[0]), MM(a_[1]))); t.SetEnd(VECTOR2I(MM(b_[0]), MM(b_[1])))
        t.SetWidth(MM(w)); t.SetLayer(layer); t.SetNet(nets[net]); t.SetLocked(True); board.Add(t)


def _via(net, at):
    v = pcbnew.PCB_VIA(board); v.SetPosition(VECTOR2I(MM(at[0]), MM(at[1])))
    v.SetWidth(MM(0.6)); v.SetDrill(MM(0.3)); v.SetNet(nets[net]); v.SetLocked(True); board.Add(v)


def _xy(ref, num):
    p = _pad(ref, num).GetPosition(); return (pcbnew.ToMM(p.x), pcbnew.ToMM(p.y))


# no transplanted vendor block on this variant: route.py / zones.py get an empty description
SCREWS_ON_BOARD = [SCREWS[2], SCREWS[3]]        # bottom-left (main board corner) and bottom-right (lobe)
CUTOUTS = [(OX + x - 0.8, OY + y - 0.8, OX + x + 0.8, OY + y + 0.8) for (x, y) in SCREWS_ON_BOARD]
os.makedirs(os.path.join(HERE, ".work"), exist_ok=True)
# the router keeps signals off the main board's bottom layer (the phone's battery plate touches it there)
# (the tongue's hand-laid pogo runs end in vias just inside it: fixed, the router leaves them)
BCU_KEEPOUT = (OX + 0.0, OY + TOP - 1.0, OX + PHONE_W, OY + BOT_Y)
TONGUE_KEEPOUT = (OX + TONGUE[0] - 0.5, OY + BOT_Y - 0.6, OX + TONGUE_E + 0.5, OY + PHONE_H)   # all hand-laid: no router
json.dump({"block_zones": [], "plane_3v3": None, "copy_box": None, "cutouts": CUTOUTS, "bcu_keepout": BCU_KEEPOUT,
           "tongue_keepout": TONGUE_KEEPOUT},
          open(os.path.join(HERE, ".work", "block.json"), "w"))

# ---------------------------------------------------------------- everything else
for ref, (x, y, rot, side) in POS.items():
    fp = load_fp(PARTS[ref][2])
    board.Add(fp)
    X, Y = T(x, y)
    fp.SetPosition(VECTOR2I(MM(X), MM(Y)))
    if side == "B":
        fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(rot)
    if ref == "J10":
        def pp(n): return [q for q in fp.Pads() if q.GetNumber() == n][0].GetPosition()
        assert pp("3").x > pp("1").x and pp("2").y > pp("1").y, "pogo pads mis-oriented"
    finish_fp(fp, ref)
    r = fp.Reference()
    r.SetTextSize(VECTOR2I(MM(SILK_H), MM(SILK_H))); r.SetTextThickness(MM(SILK_W))
    if ref in REF_FAB:
        r.SetLayer(pcbnew.F_Fab)
    if ref == "J10":                        # the pogo pads' reference (back silkscreen): no part references on the board
        r.SetVisible(False)
    if ref in REF_AT:
        r.SetTextAngleDegrees(90 if ref in REF_VERT else 0)
        r.SetPosition(VECTOR2I(MM(X + REF_AT[ref][0]), MM(Y + REF_AT[ref][1])))
    if ref.startswith("TP"):
        r.SetVisible(False)
        t = pcbnew.PCB_TEXT(board); t.SetText(TP_LABEL[CONN[ref]["1"]]); t.SetLayer(pcbnew.F_SilkS)
        t.SetTextSize(VECTOR2I(MM(0.8), MM(SILK_H))); t.SetTextThickness(MM(SILK_W))          # pin labels: the narrow lettering
        dx, dy, left = TP_LABEL_AT.get(ref, TP_LABEL_AT.get(CONN[ref]["1"], (0, 1.5, False)))
        if left:
            t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
        t.SetPosition(VECTOR2I(MM(X + dx), MM(Y + dy))); board.Add(t)

# ---------------------------------------------------------------- copper laid by hand
def _tp(ref, num):                      # pad centre, TOH coords
    p = _pad(ref, num).GetPosition()
    return (pcbnew.ToMM(p.x) - OX, pcbnew.ToMM(p.y) - OY)


def _put(ref, num, at, toward):
    """Turn ref so its other pad lies `toward` (E/S/W/N) of pad num, and move pad num onto `at` (TOH)."""
    fp = board.FindFootprintByReference(ref)
    other = "2" if num == "1" else "1"
    want = {"E": (1, 0), "S": (0, 1), "W": (-1, 0), "N": (0, -1)}[toward]
    for rot in (0, 90, 180, 270):
        fp.SetOrientationDegrees(rot)
        a, b = _tp(ref, num), _tp(ref, other)
        if (b[0] - a[0]) * want[0] + (b[1] - a[1]) * want[1] > 0.5:
            break
    a = _tp(ref, num)
    fp.SetPosition(VECTOR2I(fp.GetPosition().x + MM(at[0] - a[0]), fp.GetPosition().y + MM(at[1] - a[1])))


# Corner cuts from the hand touch-up of the routed board (2026-11-26, "Touching up the board a little"): instead
# of the default short chamfer, these corners (TOH coordinates of the corner itself) get a long 45-degree diagonal,
# this many mm back along each leg. Placed by eye for clearance and to keep neighbouring tracks parallel.
ROW_DY = 0.75                                       # REV 2: SCL / SDA / INT_DRV rows this much further south than on REV 1, so J7 can
                                                    # sit 3.75 mm from the Pico's pads; the hand corner cuts on them move along
HAND_CH = {
    (14.81, 92.3): 1.71, (3.9, 92.3): 1.9,          # +3V3 from the buck round the north-west corner
    (9.3, 114.75): 1.45, (9.3, 119.5): 0.4,         # +3V3 down to the Qwiic connector (its last corner short: straight into J3's pad)
    (16.19, 102.05): 2.06, (64.89, 103.41): 2.58,   # VSYS under the module
    (31.43, round(132.8 + ROW_DY, 2)): 5.17,        # INT_DRV, parallel to SDA's turn
    (33.97, round(132.0 + ROW_DY, 2)): 2.73, (58.55, round(132.0 + ROW_DY, 2)): 3.45,   # SDA's row to the tongue
    (60.0, round(131.2 + ROW_DY, 2)): 1.0,          # SCL's row into its tongue via
    (60.95, 122.6): 3.95,                           # the 5 V sense line down to R24
    (13.16, 98.05): 0.21,                           # BUCK_FB up into R28
    (61.8, 137.2): 0.7,                             # SDA's branch to JP1 off its tongue via
    (33.97, 113.72): 3.37, (36.51, 113.25): 3.86,   # SDA / SCL from the Pico to the Qwiic connector (SDA's row 0.02 lower in REV 2)
}


def _ch(pts, c=0.4):
    """Waypoints -> the same path with each right-angle corner cut at 45 degrees, c mm back along each leg
    (HAND_CH's size where it names the corner)."""
    out = [pts[0]]
    for a, p, b in zip(pts, pts[1:], pts[2:]):
        d1, d2 = (p[0] - a[0], p[1] - a[1]), (b[0] - p[0], b[1] - p[1])
        l1, l2 = math.hypot(*d1), math.hypot(*d2)
        if l1 < 1e-6 or l2 < 1e-6 or abs(d1[0] * d2[0] + d1[1] * d2[1]) > 1e-6:
            out.append(p)
            continue
        key = (round(p[0], 2), round(p[1], 2))
        cc = min(HAND_CH[key], l1, l2) if key in HAND_CH else min(c, l1 / 2, l2 / 2)
        out += [(p[0] - d1[0] / l1 * cc, p[1] - d1[1] / l1 * cc), (p[0] + d2[0] / l2 * cc, p[1] + d2[1] / l2 * cc)]
    return out + [pts[-1]]


def _ln(net, pts, w=0.2, layer=pcbnew.F_Cu, c=0.4):     # TOH coords, right angles cut at 45 degrees
    _trk(net, [T(*q) for q in _ch(pts, c)], w, layer)


def _vi(net, at):
    _via(net, T(*at))


def _hdr(ref, first, last, dx, at, side=None):
    """Turn an SMD female header (stock PinSocket_..._SMD: origin = body centre, pads alternating
    1.65 mm either side of the pin row) so pin `last` lies dx (sign) along x from pin `first` and, if
    side is given, pin `first`'s pad sits on that side ("N"/"S") of the row; then put the row's centre
    line at at[1] and pin `first` at x at[0] (TOH)."""
    fp = board.FindFootprintByReference(ref)
    for rot in (0, 90, 180, 270):
        fp.SetOrientationDegrees(rot)
        a, b, c = _tp(ref, first), _tp(ref, last), (pcbnew.ToMM(fp.GetPosition().x) - OX, pcbnew.ToMM(fp.GetPosition().y) - OY)
        if (b[0] - a[0]) * dx > 1.0 and abs(b[1] - a[1]) < 4.0:   # the row along x, the right way round
            if side is None or (a[1] > c[1]) == (side == "S"):
                break
    else:
        raise AssertionError(f"{ref}: no rotation fits")
    a = _tp(ref, first)
    fp.SetPosition(VECTOR2I(fp.GetPosition().x + MM(at[0] - a[0]), MM(OY + at[1])))


def _hw(ref, num):                      # a pad's half width along x on the board (mm)
    return pcbnew.ToMM(_pad(ref, num).GetBoundingBox().GetWidth()) / 2


def _dg(a, x=None, y=None):
    """The point reached from a at 45 degrees when going to x (or to y)."""
    if x is not None:
        return (x, a[1] + abs(x - a[0]) if y is None else a[1] + (abs(x - a[0]) if y > a[1] else -abs(x - a[0])))
    return (a[0] + abs(y - a[1]), y)


pk = {n: _tp("U1", n) for n in ("1", "20", "21", "22", "24", "25", "26", "27", "29", "30", "31", "32", "33", "34", "36", "37", "38", "39", "40", "D1", "D2", "D3")}
assert pk["1"][0] > pk["20"][0] and pk["1"][1] < pk["21"][1] and pk["39"][0] > pk["38"][0], "Pico: USB east, pins 1-20 on top"

# Pogo tongue, all laid by hand (straight pad entries, no
# autorouting here, more room).
# - Every pogo line runs straight up the tongue on B.Cu from its pad (the tongue's B.Cu is not under the
#   phone's battery plate; the main board's B.Cu stays GND only), so the parts on F.Cu can reach any line
#   through a via without crossing another: each pad goes straight to a via or a part.
# - Just above the pogo pads, a row of shunt parts stands on the lanes, one per line, each straight up
#   from its lane's via: TVS D3 (INT), TVS D4 (SDA), D5 (SCL), D6 (+5V) (R20, ID, below them since REV 2). Their GND pads sit
#   on one F.Cu GND bar that crosses the lanes, joined to the west GND lane.
# - The TOH memory (U5, 24C16) sits over the SDA / SCL lanes, SCL's via above it,
#   SDA's straight below pin 3; its regulator U6 faces it pin for pin, its GND straight down onto the bar, +5V
#   from the run's via at 45 degrees down into U6's input, C6 / C5 on the bar below them.
# - The INT group in the west: U8 (the INT driver) under INT_DRV's drop, R21 below its output and R22 beside
#   that (on the bar), C9 east of U8 on U6's 3.3 V from C6. The GND lane (B.Cu) runs under U8. J4 (GND / CHG) under the pogo pads' bottom row.
# - The tongue has no GND pour (no extra copper over the phone's bottom antennas): GND is the bar,
#   the two B.Cu GND lanes into the main board's pour, and vias.
def N(n):                                           # netlist name (local nets carry a "/")
    return n if n in nets else "/" + n


def _t(net, pts, w, layer=pcbnew.F_Cu):             # track through TOH points
    _trk(N(net), [T(*p) for p in pts], w, layer)


def _v(net, p):
    _via(N(net), T(*p))


def _sot(ref, at, cond):
    """Turn ref so cond(pads) holds, centred at `at` (TOH); returns its pads (TOH)."""
    fp = board.FindFootprintByReference(ref)
    fp.SetPosition(VECTOR2I(MM(T(*at)[0]), MM(T(*at)[1])))
    for rot in (0, 90, 180, 270):
        fp.SetOrientationDegrees(rot)
        q = {p_.GetNumber(): _tp(ref, p_.GetNumber()) for p_ in fp.Pads()}
        if cond(q):
            return q
    raise AssertionError(f"{ref}: no rotation fits")


P = {n: _tp("J10", n) for n in "1234567"}
assert abs(P["3"][0] - P["1"][0] - 2.9) < 0.01 and P["2"][1] > P["1"][1], "pogo pad layout changed"
WP, W5, WG = 0.3, 1.0, 0.5                          # phone lines (>= 0.25), +5V (2 A), the GND bar
WGL, WCH = 0.8, 1.0                                 # the GND lane and CHG: 2 A (the phone's 5 V and its charging input)
X_GW, X_INT, X_ID, X_SDA, X_SCL, X_5V = P["1"][0] - 1.75, P["4"][0] - 1.45, P["3"][0], P["6"][0] - 1.45, P["5"][0], P["7"][0]
Y_V = BOT_Y + 0.4                                   # SDA / SCL come up onto F.Cu here, just inside the tongue
Y_VSDA = Y_V + 1.3                                  # SDA's via lower, where its branch to JP1 leaves (the touch-up)
Y_RUN = BOT_Y + 1.1                                 # the +5V run
Y_SCL, Y_SDA, Y_DRV = 131.2 + ROW_DY, 132.0 + ROW_DY, 132.8 + ROW_DY   # rows along the main board's bottom (F.Cu), from the Pico's pins 27 / 26 / 25
Y_VR, Y_BAR = P["1"][1] - 1.55, P["1"][1] - 4.15    # the shunt row's vias, and the GND bar

# B.Cu lanes, straight up from the pogo pads (bottom-row lines out sideways between the pads first)
_t("I2C_SDA", [P["6"], (X_SDA, P["6"][1] - (P["6"][0] - X_SDA)), (X_SDA, Y_VR)], WP, pcbnew.B_Cu)   # 45 degrees out of the round pad
_t("I2C_SCL", [P["5"], (X_SCL, Y_VR)], WP, pcbnew.B_Cu)
_t("TOH_ID", [P["3"], (X_ID, Y_VR)], WP, pcbnew.B_Cu)
_t("TOH_INT", [P["4"], (X_INT, P["4"][1] - (P["4"][0] - X_INT)), (X_INT, Y_VR)], WP, pcbnew.B_Cu)
_t("+5V", [P["7"], (X_5V, Y_VR)], W5, pcbnew.B_Cu)

# the shunt row: a via on each lane, the part straight up from it, its GND pad on the bar
for ref, net_, x in (("D3", "TOH_INT", X_INT), ("D4", "I2C_SDA", X_SDA),        # R20 (ID) left the row in REV 2 (below)
                     ("D5", "I2C_SCL", X_SCL), ("D6", "+5V", X_5V)):
    _v(net_, (x, Y_VR))
    _put(ref, "1", (x, Y_BAR + 1.4), "N")                                # pad 1 (line / cathode) south, pad 2 (GND / anode) north
    assert abs(_tp(ref, "2")[1] - Y_BAR) < 0.01
    _t(net_, [(x, Y_VR), _tp(ref, "1")], WP)
# ---- the TOH memory (the tongue at about its original width): U5 over the
# SDA / SCL lanes, U6 facing it pin for pin, C6 and C5 on the bar below them
U5X, U5Y = X_SDA + 1.4, Y_RUN + 3.7
u5 = _sot("U5", (U5X, U5Y), lambda q: q["1"][0] < U5X - 0.5 and q["1"][1] < q["3"][1])   # pins 1-3 west, SCL on top
assert u5["3"][0] - 0.6625 < X_SDA < u5["3"][0] + 0.6625, "SDA's lane under U5's pin 3"
Y_SCLV, Y_SDAV = u5["1"][1] - 0.95, u5["3"][1] + 0.8     # SCL's via above U5 (over pin 5), SDA's straight below pin 3
_t("I2C_SDA", [(X_SDA, Y_VR), (X_SDA, Y_SDAV), (X_SDA, Y_VSDA)], WP, pcbnew.B_Cu)
_t("I2C_SCL", [(X_SCL, Y_VR), (X_SCL, Y_SCLV), (X_SCL, Y_V)], WP, pcbnew.B_Cu)
# U5's SDA through JP3 (REV 2: a jumper to take the memory off the bus), west of U5, its pads one
# above the other: pad 2 level with pin 3, straight out of it; pad 1 north, up into a via and east on the bottom
# layer onto SDA's lane (which runs on under U5, no longer up to the top layer below pin 3).
X_JP = u5["3"][0] - 1.46
_put("JP3", "2", (X_JP, u5["3"][1]), "N")
jpm, jpb = _tp("JP3", "2"), _tp("JP3", "1")
Y_JPV = jpb[1] - 0.45 - 0.2 - 0.35
_t("MEM_SDA", [u5["3"], jpm], 0.25)
_v("I2C_SDA", (X_JP, Y_JPV)); _t("I2C_SDA", [jpb, (X_JP, Y_JPV)], 0.25); _t("I2C_SDA", [(X_JP, Y_JPV), (X_SDA, Y_JPV)], WP, pcbnew.B_Cu)
assert jpm[0] + 0.45 + 0.2 <= u5["3"][0] - 0.6625 + 1e-6 and X_JP + 0.3 + 0.2 < u5["1"][0] - 0.6625, "JP3 and its via west of U5's pads"
assert Y_JPV - 0.3 > u5["1"][1] - 1.75, "JP3's via beside U5"
_v("I2C_SCL", (X_SCL, Y_SCLV)); _ln("/I2C_SCL", [u5["1"], (u5["1"][0], Y_SCLV), (X_SCL, Y_SCLV)], WP)   # up out of pin 1, east
_v("I2C_SDA", (X_SDA, Y_VSDA))
_v("I2C_SCL", (X_SCL, Y_V))
xm = U5X                                                  # U5's GND (pin 2) to its WP (pin 5) under the body
_t("GND", [(u5["2"][0] + 0.6625, u5["2"][1]), (xm, u5["2"][1]), (xm, u5["5"][1]), (u5["5"][0] - 0.6625, u5["5"][1])], 0.25)
U6X = U5X + 4.6
u6 = _sot("U6", (U6X, U5Y), lambda q: q["3"][0] > U6X + 0.5)                 # input east, GND / output west
assert abs(u6["2"][1] - u5["4"][1]) < 0.01 and abs(u6["1"][1] - u5["5"][1]) < 0.01, "U6 faces U5 pin for pin"
_t("3V3_MEM", [u5["4"], u6["2"]], 0.3)                                       # U5's VCC straight into U6's output
_t("GND", [u5["5"], u6["1"]], 0.3)                                           # U5's WP straight into U6's GND
X_C6 = (X_SCL + X_5V) / 2                              # between D5 and D6 on the bar, straight below U5's VCC pad
_put("C6", "1", (X_C6, Y_BAR - 1.65), "S")                                   # U5's supply cap, GND pad on the bar
assert abs(X_C6 - u5["4"][0]) < 0.6625 - 0.15
_c6 = _tp("C6", "1")                                                          # straight down out of U5's VCC, 45 degrees, down into C6
_t("3V3_MEM", [u5["4"], (u5["4"][0], _c6[1] - 0.6 - abs(X_C6 - u5["4"][0])), (X_C6, _c6[1] - 0.6), _c6], 0.3)
_t("GND", [(u6["1"][0] + 0.6625, u6["1"][1]), (U6X, u6["1"][1]), (U6X, Y_BAR)], 0.3)   # U6's GND under its body, down onto the bar
_put("C5", "1", (u6["3"][0], Y_BAR - 1.65), "S")                              # U6's input cap straight below its input
_t("+5V", [u6["3"], _tp("C5", "1")], 0.4)
Y5V = (Y_RUN - 0.75, Y_RUN, Y_RUN + 0.75)                    # three vias where the +5V lane comes up (2 A)
_t("+5V", [(X_5V, Y_VR), (X_5V, Y5V[2]), (X_5V, Y5V[1]), (X_5V, Y5V[0])], W5, pcbnew.B_Cu)
for y_ in Y5V:
    _v("+5V", (X_5V, y_))
d5 = u6["3"][0] - (X_5V + 0.7)
_t("+5V", [(X_5V, Y_RUN), (X_5V + 0.7, Y_RUN), (u6["3"][0], Y_RUN + d5), u6["3"]], 0.4)   # the run: east, 45 degrees, down into U6's input
X_BE = u6["3"][0]
assert X_BE + 0.475 + 0.3 < TONGUE_E and u6["3"][0] + 0.6625 + 0.3 < TONGUE_E, "U6 / C5 inside the tongue's east edge"
_t("GND", [(X_GW, Y_BAR), (X_BE, Y_BAR)], WG)                                # the GND bar
_v("GND", (X_GW, Y_BAR))

# ---- the ID resistor (REV 2: easier to lift, and a larger spare beside it): out of the TVS row, where
# it sat 1.45 mm from its neighbours, into the free top layer below the lane vias (over the pogo pads, which are on
# the bottom): R30 (0805, not fitted, for your own value) on top, R20 (0603) under it, both lying east-west. ID comes
# out of its lane's via south and east into their west pads; GND comes down from the bar between D5 and D6, past the
# via row, west into their east pads. The CHG run passes south-west of them.
_v("TOH_ID", (X_ID, Y_VR))
Y_R30, Y_R20 = Y_VR + 1.35, Y_VR + 3.04
X_IDP = X_ID + 1.12 + 1.15                               # both resistors' ID pads, one above the other (1.15 mm east, 2026-12-08: clear of CHG's name above J4's pad)
X_GD = X_5V - 0.8                                        # GND's way down: between D5 and D6, east of SCL's via, 0.8 west of +5V's
_put("R30", "1", (X_IDP, Y_R30), "E")
_put("R20", "1", (X_IDP, Y_R20), "E")
r30i, r30g, r20i, r20g = _tp("R30", "1"), _tp("R30", "2"), _tp("R20", "1"), _tp("R20", "2")
_t("TOH_ID", [(X_ID, Y_VR), (X_ID, Y_R30), r30i], WP)                           # out of the via south, east into R30
_t("TOH_ID", [r30i, r20i], WP)                                                  # and on down into R20
_t("GND", [(X_GD, Y_BAR), (X_GD, Y_R20), r20g], 0.3)                           # from the bar down, west into R20
_t("GND", [(X_GD, Y_R30), r30g], 0.3)                                          # and into R30
assert r30g[0] + 0.5125 + 0.15 + 0.2 < X_GD and r20g[0] + 0.4 + 0.15 + 0.2 < X_GD, "GND's way down east of the pads"
assert X_SCL + 0.3 + 0.15 + 0.2 < X_GD < X_5V - 0.3 - 0.15 - 0.2, "GND's way down between SCL's and +5V's vias"
assert Y_R30 - 0.95 >= Y_VR + 0.3 - 1e-6 and Y_R30 + 0.95 <= Y_R20 - 0.73 + 1e-6, "R30 below the vias, R20 below R30"
# "ID" with a bracket round both resistors, so it is clear what it names: a line east of GND's way
# down from R30's top to R20's bottom, a short tick west at each end towards the parts, and one east to the name.
X_BR = X_GD + 0.55                                       # 0.15 (GND's track) + 0.2 clearance + 0.2 from its edge
Y_BR0, Y_BR1 = Y_R30 - 0.7, Y_R20 + 0.5
for (xa, ya, xb, yb) in ((X_BR, Y_BR0, X_BR, Y_BR1), (X_BR - 0.3, Y_BR0, X_BR, Y_BR0), (X_BR - 0.3, Y_BR1, X_BR, Y_BR1),
                         (X_BR, (Y_BR0 + Y_BR1) / 2, X_BR + 0.45, (Y_BR0 + Y_BR1) / 2)):
    g_ = pcbnew.PCB_SHAPE(board); g_.SetShape(pcbnew.SHAPE_T_SEGMENT); g_.SetLayer(pcbnew.F_SilkS); g_.SetWidth(MM(SILK_W))
    (X1_, Y1_), (X2_, Y2_) = T(xa, ya), T(xb, yb); g_.SetStart(VECTOR2I(MM(X1_), MM(Y1_))); g_.SetEnd(VECTOR2I(MM(X2_), MM(Y2_))); board.Add(g_)
t_ = pcbnew.PCB_TEXT(board); t_.SetText("ID"); t_.SetLayer(pcbnew.F_SilkS)                   # labelled
t_.SetTextSize(VECTOR2I(MM(0.8), MM(SILK_H))); t_.SetTextThickness(MM(SILK_W)); t_.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
X_, Y_ = T(X_BR + 0.45 + 0.25, (Y_BR0 + Y_BR1) / 2); t_.SetPosition(VECTOR2I(MM(X_), MM(Y_))); board.Add(t_)
assert X_BR + 0.45 + 0.25 + 2 * 0.8 + 0.5 <= TONGUE_E, "ID's name inside the tongue's east edge"

# ---- INT group, west (REV 2): U8 where REV 1's Q1 sat, its enable (pin 1) under INT_DRV's drop and its
# input (pin 2) tied to it, GND (pin 3) onto the GND lane like Q1's source. Its output (pin 4) runs down through R21
# into the INT node at R22 (on the bar); its supply (pin 5) east along U6's 3.3 V row, through C9 (whose GND runs
# straight down onto the bar). R26, the enable's pull-down, sits on the main board by GP19 (below).
S_W = 1.2                                                  # REV 2: 1.2 mm further west than at first, for JP3
X_R = X_INT + 1.1 - S_W                                    # C9's column, east of U8's courtyard
X_DRV = X_INT - 0.5 - S_W
u8 = _sot("U8", (X_DRV - 0.95, Y_RUN + 0.15 + 2.05),
          lambda q: q["1"][0] > q["3"][0] + 1 and q["1"][1] < q["5"][1] - 1 and abs(q["1"][0] - q["5"][0]) < 0.01)
assert abs(u8["1"][0] - X_DRV) < 0.01, "U8's enable under INT_DRV's drop"
_ln("/INT_DRV", [pk["25"], (pk["25"][0], Y_DRV), (X_DRV, Y_DRV), u8["1"]], 0.2)   # GP19: down, east, down into U8's enable
_t("INT_DRV", [u8["1"], u8["2"]], 0.2)                                         # and its input: enabled = high
Y_INTV = Y_BAR - 2.09                                       # INT's via, where REV 1's was
_v("TOH_INT", (X_INT, Y_INTV))
_t("TOH_INT", [(X_INT, Y_VR), (X_INT, Y_INTV)], WP, pcbnew.B_Cu)
X_R22, X_R21 = X_INT - 1.45, u8["4"][0]                    # R22 where REV 1's was (clear of D3); R21 straight under U8's output (straight entries)
_put("R22", "1", (X_R22, Y_BAR - 1.65), "S")                                   # INT pull-down, GND pad on the bar
r22i = _tp("R22", "1")
_t("TOH_INT", [(X_INT, Y_INTV), (X_INT - (r22i[1] - Y_INTV), r22i[1]), r22i], WP)   # INT's via west into R22
_put("R21", "1", (X_R21, Y_BAR - 2.775), "S")                                  # pad 1 (U8's output) north, pad 2 (INT) south
r21o, r21i = _tp("R21", "1"), _tp("R21", "2")
_t("INT_OUT", [u8["4"], r21o], 0.25)                                          # straight down out of U8 into R21
_t("TOH_INT", [r21i, (r21i[0] + 0.775, r21i[1]), (r21i[0] + 0.775 + (r21i[1] - r22i[1]), r22i[1]), r22i], WP)   # east out of the pad, 45 degrees up, east into R22
assert r21i[0] + 0.775 + (r21i[1] - r22i[1]) + 0.3 <= r22i[0] - 0.475 + 1e-6, "INT's 45-degree step between R21 and R22, clear of both pads"
gq = (u8["3"][0], u8["3"][1] - 1.3)
_v("GND", gq); _t("GND", [u8["3"], gq], 0.4); _t("GND", [gq, (X_GW, gq[1])], 0.4, pcbnew.B_Cu)   # U8's GND onto the GND lane
_put("C9", "1", (X_R, u8["5"][1]), "N")                                         # U8's supply cap: 3.3 V pad on U8's supply row, GND north
c9g = _tp("C9", "2")                                                            # (REV 2: INT's via is right below it)
gc9 = (c9g[0], c9g[1] - 0.45 - 0.2 - 0.35)                                      # C9's GND: up into a via, west onto the GND lane on the bottom
_v("GND", gc9); _t("GND", [c9g, gc9], 0.3); _t("GND", [gc9, (X_GW, gc9[1])], 0.4, pcbnew.B_Cu)
assert gc9[0] - 0.3 - 0.2 > u8["1"][0] + 0.3, "C9's GND via east of U8's enable pad"
# U8's 3.3 V: from C6's pad west along a row above the shunt row, up a column between C9 and JP3, west through C9 into U8
c6m = _tp("C6", "1")
X_M = X_JP - 0.45 - 0.25 - 0.15
assert X_M - 0.15 - 0.2 > X_R + 0.475 and X_M + 0.15 + 0.2 <= X_JP - 0.45 + 1e-6, "3V3_MEM's column between C9 and JP3"
assert X_M - 0.15 - 0.2 > X_INT + 0.3, "3V3_MEM's column east of INT's via"
_ln("/3V3_MEM", [c6m, (X_M, c6m[1]), (X_M, u8["5"][1]), u8["5"]], 0.3)
assert r21o[1] + 0.825 - 1.48 >= (u8["1"][1] + u8["4"][1]) / 2 + 2.05 + 0.05, "R21's courtyard below U8's"
t_ = pcbnew.PCB_TEXT(board); t_.SetText("JP3"); t_.SetLayer(pcbnew.F_SilkS)                   # JP3: the front says only JP3, the back what it does
t_.SetTextSize(VECTOR2I(MM(0.7), MM(SILK_H))); t_.SetTextThickness(MM(SILK_W))
X_, Y_ = T(X_JP, jpm[1] + 0.79 + 0.25 + SILK_H / 2); t_.SetPosition(VECTOR2I(MM(X_), MM(Y_))); board.Add(t_)   # below it (review, 2026-12-09):
                                                                                                         # between its courtyard and D3 / D4's
assert X_R21 + 0.73 <= X_R22 - 0.73 + 1e-6 and r22i[0] + 0.475 + 0.2 <= X_INT - 0.3, "R21 / R22 / INT's via side by side"

# ---- the I2C rows from the Pico (pins 26 / 27) along the main board's bottom to the SDA / SCL vias
_ln("/I2C_SDA", [pk["26"], (pk["26"][0], Y_SDA), (X_SDA, Y_SDA), (X_SDA, Y_VSDA)], WP)
_ln("/I2C_SCL", [pk["27"], (pk["27"][0], Y_SCL), (X_SCL, Y_SCL), (X_SCL, Y_V)], WP)
assert pk["25"][0] < pk["26"][0] < pk["27"][0] < X_DRV < X_SDA < X_SCL, "row order"

# ---- CHG to J4 (wire pads at the tongue's bottom, under the pogo pads' bottom row, on F.Cu): CHG from its lane's via,
# 45 degrees down into its pad; GND from a via on the GND lane, east into its pad
NCHG = N("CHG_IN")
vch = ((P["1"][0], Y_VR), (P["1"][0] - 0.55, Y_VR - 0.55), (P["1"][0] + 0.55, Y_VR - 0.55))   # three vias (2 A into the phone)
_t("CHG_IN", [P["1"], vch[0]], WCH, pcbnew.B_Cu)
for v_ in vch:
    _v("CHG_IN", v_)
    if v_ != vch[0]:
        _t("CHG_IN", [vch[0], v_], 0.8, pcbnew.B_Cu); _t("CHG_IN", [vch[0], v_], 0.8)
j4 = {n: _tp("J4", n) for n in "12"}
assert j4["1"][0] - 1.1 > X_GW + 0.3 + 0.2, "J4's GND pad east of the GND lane's via"
y_c = j4["2"][1] - 0.9 - 0.6
_t("CHG_IN", [(P["1"][0], Y_VR), (P["1"][0], y_c - (j4["2"][0] - P["1"][0])), (j4["2"][0], y_c), j4["2"]], WCH)
gjs = [(X_GW, y_) for y_ in (j4["1"][1] - 0.6, j4["1"][1], j4["1"][1] + 0.55)]   # three vias into J4's GND pad (2 A)
for g_ in gjs:
    _v("GND", g_); _t("GND", [g_, (j4["1"][0], g_[1])], 0.6)                   # each straight east into the pad (no fan of odd angles)
assert all(abs(g_[1] - j4["1"][1]) + 0.3 <= 0.9 for g_ in gjs), "J4's GND feeds within its pad's height"
gj = gjs[1]
_t("GND", [gjs[2], gjs[1]], 0.4, pcbnew.B_Cu)                                 # the last via, by the corner: a narrower join
_t("GND", [gjs[1], gjs[0], (X_GW, P["2"][1])], WGL, pcbnew.B_Cu)               # J4's GND vias up the lane
_t("GND", [(X_GW, P["2"][1]), P["2"]], WGL, pcbnew.B_Cu)                       # the lane into pogo pad 2
_t("GND", [(X_GW, P["2"][1]), (X_GW, Y_BAR), (X_GW, gq[1]), (X_GW, BOT_Y - 0.6)], WGL, pcbnew.B_Cu)   # the lane: B.Cu under the INT group's parts, on into the main board's pour
assert TONGUE[0] + 0.3 <= min(u8["3"][0] - 0.3, _tp("R21", "1")[0] - 0.475, X_GW - WGL / 2, gj[0] - 0.3) + 1e-6 and X_GW + WGL / 2 + 0.3 < P["1"][0] - 1.0 + 1e-6, "tongue's west edge and GND lane clear"
for n, lab in (("1", "GND"), ("2", "CHG")):                                  # labels, pin-label letters: both above their pads (
    t = pcbnew.PCB_TEXT(board); t.SetText(lab); t.SetLayer(pcbnew.F_SilkS)      # REV 2: the ID pair moved east for CHG's)
    t.SetTextSize(VECTOR2I(MM(0.8), MM(SILK_H))); t.SetTextThickness(MM(SILK_W))
    X_, Y_ = T(j4[n][0], j4[n][1] - 0.9 - 0.15 - 0.5)
    t.SetPosition(VECTOR2I(MM(X_), MM(Y_))); board.Add(t)

# ---- +5V on the main board: from the run's via north, east straight into D1's anode, and on to R23
_put("D1", "1", (PHONE_W - EDGE_KEEP - 2.1, 133.3), "W")        # SS34 (SMA): its silk 0.5 inside the edges
d1k, d1a = _tp("D1", "1"), _tp("D1", "2")
assert min(d1k[1], d1a[1]) - 0.6 > ZB[1], "D1 below the bottom soldering zone"
_t("+5V", [(X_5V, Y5V[2]), (X_5V, Y5V[1]), (X_5V, Y5V[0]), (X_5V, d1a[1]), d1a], W5)   # 2 A, through all three vias
x39 = pk["39"][0]
yk = d1k[1] - 0.9 - 0.4
_ln("/VSYS", [d1k, (d1k[0], yk), (x39, yk - (d1k[0] - x39)), pk["39"]], 0.8)        # 2 A
assert yk - (d1k[0] - x39) > PICO_AT[1] + PAD_OUT, "VSYS's diagonal below pin 39's pad"

# phone 5 V presence sense (below): R23's +5V pad from the +5V line above, 45 degrees off the line, then straight in
Y_SN = 130.95                                         # 0.3 north of the SCL row's level: JP1's SDA line passes between R23's pads, clear of D1
_put("R23", "2", (62.65, Y_SN), "S")                  # pad 2 (sense) north, pad 1 (+5V) south; R23 / R24 0.1 apart: JP1's SDA line between them
_put("R24", "1", (60.95, Y_SN), "S")                   # pad 1 (sense) north, pad 2 (GND, solid into the pour) south
_pad("R24", "2").SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
r23a, r23b, r24a = _tp("R23", "1"), _tp("R23", "2"), _tp("R24", "1")
assert r23b[1] - 0.475 > PICO_AT[1] + PAD_OUT + 0.6, "R23 clear of pin 38's pad and spokes"
assert r24a[0] - 0.475 - 0.3 > X_SCL + WP / 2, "R24 east of SCL's drop"
_t("+5V", [(X_5V, d1a[1]), (X_5V, r23a[1] + 0.75), (r23a[0], r23a[1] + 0.45), r23a], 0.3)

# SWD: Raspberry Pi's 3-pin debug connector (J1, JST SH top entry, as on the Pico H) west of the
# Pico's debug pads (its bottom end, now the west end). Its pads face west, away from the Pico, and the tracks run in
# under its body, between its mounting pads, into the pads' inner ends: from that side the pins come in the debug pads'
# own order (SWCLK, GND, SWDIO north to south), so no crossover (turn it 180 degrees). 45 degrees from the debug
# pads' 2.54 mm pitch to the connector's 1.0 mm.
fj = board.FindFootprintByReference("J1")
for rot in (0, 90, 180, 270):
    fj.SetOrientationDegrees(rot)
    mpx = [pcbnew.ToMM(q.GetPosition().x) - OX for q in fj.Pads() if q.GetNumber() == "MP"]
    if all(x_ > _tp("J1", "2")[0] + 1.5 for x_ in mpx):
        break
X_J1, Y_J1 = 10.375, PICO_AT[1]                         # pin 2 (GND), level with the Pico's GND debug pad; 1.5 mm further west
                                                        # in REV 2 for the iron (3.6 mm from the debug pads to its courtyard)
a_ = _tp("J1", "2"); fj.SetPosition(VECTOR2I(fj.GetPosition().x + MM(X_J1 - a_[0]), fj.GetPosition().y + MM(Y_J1 - a_[1])))
j1 = {n: _tp("J1", n) for n in "123"}
assert j1["1"][1] < j1["2"][1] < j1["3"][1], "J1: SWCLK north, SWDIO south, as the debug pads"
for q in fj.Pads():
    if q.GetNumber() in ("2", "MP"):
        q.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
X_JOG = 16.0
assert X_JOG + (j1["1"][1] - pk["D1"][1]) + 0.1 <= pk["D1"][0] - _hw("U1", "D1") + 0.05, "the jogs start at the debug pads' ends"
_ln("/SWCLK", [pk["D1"], (X_JOG + (j1["1"][1] - pk["D1"][1]), pk["D1"][1]), (X_JOG, j1["1"][1]), j1["1"]], 0.2)
_ln("GND", [pk["D2"], j1["2"]], 0.3)
_ln("/SWDIO", [pk["D3"], (X_JOG + (pk["D3"][1] - j1["3"][1]), pk["D3"][1]), (X_JOG, j1["3"][1]), j1["3"]], 0.2)
# Utility pads J2 (3V3, VSYS) in line with the Pico's top pad row, pointing north into the free area
# like its pins (GND: its own pins 3, 8, 13, 18 on that row). On its 2.54 mm grid, one position left
# empty past pin 20 so a slip of the iron can't bridge GP15 to VSYS. Both supplies are on the Pico's
# tongue side, behind the I2C / INT exits, so they cross under the module on F.Cu (no 5 V on B.Cu),
# each in a row 2 mm inside the pads' inner ends (room for the GND pads' thermal spokes): VSYS (pin 39)
# jogs round the test-point keep-out (and where REV 1 had a receptacle-peg hole), runs west under the top row, and
# steps up past pin 18 to pass above the top-left alignment hole into its pad; 3V3 (pin 36) jogs round
# the TP6 keep-out and runs west below that hole and above the SWD pads, then up into its pad.
# The female headers are SMD (KiCad's PinSocket_1xNN_P2.54mm_Vertical_SMD): their pads alternate 1.65 mm
# either side of the pin row (each 1.9 x 1.0 mm, 0.7 .. 2.6 mm off the row), so every pin column has one pad.
# J2 and J5 / J6 share a row YHDR north of the Pico's top pads, clear of their soldering zone, with the pins'
# labels between (the header on the Pico's pads made soldering the Pico afterwards very hard).
p20 = _tp("U1", "20")
Y_LAB = PICO_AT[1] - 14.0 - 0.3 - HDR_UP              # the labels' baseline (REV 2: HDR_UP further north), where REV 1's longer top pads ended (text runs north):
                                                      # the labels and the headers stay put, the shorter pads give the iron 1.5 mm more
YHDR = Y_LAB - 3.6 - 0.4 - 2.6                        # the header row: its south pads end 0.4 north of the longest label
assert YHDR + 2.6 < ZT[0], "the headers' pads outside the Pico's top soldering zone"
assert YHDR - 2.6 > TOP + 1.3 + 0.4, "the headers' north pads clear of the cover's rib"
# REV 2 (review, 2026-12-09): J2, J6 and J5 on one 2.54 mm grid with one position empty between J2 and J6 and between
# J6 and J5, so one continuous 1x25 header (positions 4 and 15 pulled) plugs into all three. J5 sits on the Pico's grid
# (REV 1's 0.5 mm gap east of it put its body 0.3 mm past the board's east edge); J6 and J2 one pitch (HDR_SH) west of
# it: each J6 track takes a 45-degree jog of HDR_SH just below the labels, J2's VSYS one just below the socket.
HDR_SH = 2.54
_hdr("J2", "1", "3", +1, (p20[0] - 4 * 2.54 - HDR_SH, YHDR), side="N")   # 3V3, GND, VSYS west to east (a GND pin)
j2 = {n: _tp("J2", n) for n in "123"}
assert abs(j2["3"][0] - (p20[0] - 2 * 2.54 - HDR_SH)) < 0.01 and j2["2"][1] > YHDR, "J2: GND's pad south (3V3 / VSYS north, as the 1x2 had)"
# J5 / J6: two 1x10 female headers in a row, pin n north of the Pico's pin n, joined to its pad by a straight
# track (between the neighbouring pins' pads for the pins whose pad sits north of the row). J5 sits J5_GAP east of
# the Pico's pin grid, so the two sockets' bodies (nominally 25.4 mm each) don't touch (2026-11-26, the first
# production order): its tracks take a 45-degree jog of J5_GAP just below the sockets' south pads.
# The two socket sources' feet are mirror images (design.SOCKET_1X10): pin 1's pad south of the row for YQ
# (_Pin1Right), north for ZQ (_Pin1Left). The tracks are the same either way: straight down from each pad.
S1 = "S" if SOCKETS_1X10[SOCKET_1X10][1] == "Pin1Right" else "N"
_hdr("J5", "1", "10", -1, (_tp("U1", "1")[0], YHDR), side=S1)            # pins 1-10, over the Pico's pins
_hdr("J6", "1", "10", -1, (_tp("U1", "11")[0] - HDR_SH, YHDR), side=S1)  # pins 11-20, one pitch west
assert abs(_tp("J5", "10")[0] - _tp("J6", "1")[0] - 2 * 2.54) < 0.01 and abs(_tp("J6", "10")[0] - j2["3"][0] - 2 * 2.54) < 0.01, "one grid, one gap each"
assert _tp("J5", "1")[0] + 1.27 < PHONE_W - EDGE_KEEP - 0.1, "J5's body inside the board's east edge"
y_po = PICO_AT[1] - PAD_OUT_N                                        # the Pico's top pads' outer ends
y_jog = Y_LAB + 0.1                                                  # J6's jogs: just below the labels (which sit on their tracks)
assert y_jog + HDR_SH + 0.3 <= y_po, "the jog and a straight entry fit between the labels and the pads"
def _hpin(n):                                                        # the header pin for the Pico's top-row pin n
    return ("J5", str(n)) if n <= 10 else ("J6", str(n - 10))
for n in range(1, 21):
    ref, num = _hpin(n)
    q, pp = _tp(ref, num), _tp("U1", str(n))
    off = 0.0 if ref == "J5" else -HDR_SH
    assert abs(q[0] - off - pp[0]) < 0.01, "J5's pin n over the Pico's pin n, J6's one pitch west of it"
    net_ = _pad("U1", str(n)).GetNetname()
    pts_ = [T(*q), T(q[0], y_po)] if not off else [T(*q), T(q[0], y_jog), T(pp[0], y_jog + HDR_SH), T(pp[0], y_po)]
    _trk(net_, pts_, 0.4 if net_ == "GND" else 0.25)
assert j2["1"][0] - 0.8 > EDGE_KEEP + 1.5, "J2's west pad clear of the board edge"
YIN_T = PICO_AT[1] - PAD_IN                          # the top pads' inner ends
AHT = (PICO_AT[0] - 23.5, PICO_AT[1] - 5.7)           # top-left alignment hole (2.2 mm)
Y_VS, Y_VS2, Y_33 = YIN_T + 2.0, YIN_T + 0.64, AHT[1] + 1.1 + 0.25 + 0.15 + 0.3
assert Y_VS2 + 0.3 + 0.25 < AHT[1] - 1.1 and Y_33 + 0.15 + 0.2 < pk["D1"][1] - 0.8, "VSYS above, 3V3 below the alignment hole"
x_vj = pk["39"][0] - 2.1                              # VSYS's run north, west of the peg hole and TP1's keep-out
x_vs = AHT[0] + 3.1                                   # where VSYS steps up, past pin 18 (GND) and the hole
_ln("/VSYS", [pk["39"], (pk["39"][0], PICO_AT[1] + 5.8), (x_vj, PICO_AT[1] + 5.8 - 2.1), (x_vj, Y_VS), (x_vs, Y_VS), (x_vs - (Y_VS - Y_VS2), Y_VS2),
              (j2["3"][0] + HDR_SH, Y_VS2), (j2["3"][0] + HDR_SH, YHDR + 0.3 + HDR_SH), (j2["3"][0], YHDR + 0.3), j2["3"]], 0.6)
                                                                    # to U7 and J2 (REV 2: one pitch west, its jog just below the socket)

# The 3.3 V buck for J2's 3V3 (the Pico's 3V3(OUT) was the only 3.3 V there). In the corner
# west of J2, from VSYS (so D1 keeps it from feeding the phone). Laid out to the TLV62569
# datasheet's rules (10.1): CIN, COUT and the inductor as close to the IC as the courtyards allow, both caps'
# low sides on one top-layer GND joint with vias into the B.Cu GND plane right there, FB away from SW.
# U7: EN, GND, SW west; FB, VIN east. EN tied to VIN under the body (a stair, straight into both).
# - VIN straight east into C7 (CIN), which takes VSYS from the east: the input loop is pin 4 - C7 - vias - pin 2.
# - SW straight west into L1 (pads stacked: SW north, 3V3 south); L1's 3V3 straight east into C8 (COUT).
# - C7's and C8's GND pads joined by a wide top-layer track, two vias on it; pin 2 west to two vias.
# - FB: R29 / R28 in a row north of the IC (between J2's pin labels' rows), FB node short and east of the IC.
# - 3V3 out of L1 west, up the board's west edge and east along a run into J2's pad 1 and R28's top.
X_VS = j2["3"][0] + HDR_SH                                                            # VSYS's run (REV 2: J2 one pitch west of it)
UX, UY = j2["1"][0] + HDR_SH - 0.1, Y_LAB + HDR_UP + 3.8                              # the buck where it was before REV 2's header moves
u7 = _sot("U7", (UX, UY), lambda q: q["1"][0] < UX - 0.5 and q["1"][1] < q["3"][1])
ie, iv = (u7["1"][0] + 0.6625, u7["1"][1]), (u7["4"][0] - 0.6625, u7["4"][1])        # EN's / VIN's inner ends
_t("VSYS", [ie, (UX, ie[1]), (UX, iv[1]), iv], 0.2)                                   # EN to VIN under the body
_put("C7", "1", (UX + 3.05, u7["4"][1]), "S")                                         # CIN: pad 1 level with VIN, GND south
c7 = (_tp("C7", "1"), _tp("C7", "2"))
_t("VSYS", [u7["4"], c7[0]], 0.5)                                                    # VIN straight east into C7
_t("VSYS", [(X_VS, c7[0][1]), c7[0]], 0.5)                                           # VSYS straight west into C7
_put("L1", "1", (UX - 4.4, u7["3"][1] + 0.4), "S")                                    # pads stacked: 1 (SW) north, 2 (3V3) south
l1 = (_tp("L1", "1"), _tp("L1", "2"))
_t("BUCK_SW", [u7["3"], (l1[0][0] + 2.0, u7["3"][1])], 0.6)                          # SW straight west into L1
_put("C8", "1", (l1[1][0] + 2.0 + 0.6 + 0.5, l1[1][1]), "E")                          # COUT: pad 1 (3V3) west, GND east
c8 = (_tp("C8", "1"), _tp("C8", "2"))
_t("+3V3", [(l1[1][0] + 2.0, l1[1][1]), c8[0]], 0.6)                                 # L1 straight east into C8
gc1, gc2 = (c7[1][0], (c7[1][1] + c8[1][1]) / 2 + 0.2), ((c7[1][0] + c8[1][0]) / 2 + 0.2, c8[1][1])
_t("GND", [c7[1], gc1, (c7[1][0], c8[1][1]), gc2, c8[1]], 0.6)                       # C7's GND down, west into C8's (a vertex at each via)
gu1, gu2 = (u7["2"][0] - 1.55, u7["2"][1]), (u7["2"][0] - 2.55, u7["2"][1])
_t("GND", [u7["2"], gu1, gu2], 0.4)                                                  # pin 2 west to its two vias
for g_ in (gc1, gc2, gu1, gu2):
    _v("GND", g_)
for r_, n_ in (("U7", "2"), ("C7", "2"), ("C8", "2")):
    _pad(r_, n_).SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
# feedback: R29 (GND west, FB east) and R28 (FB west, 3V3 east) in a row north of the IC, the FB node between them
Y_FB = UY - 2.6
_put("R29", "1", (UX + 0.5, Y_FB), "W")
_put("R28", "2", (UX + 2.15, Y_FB), "E")
r28, r29 = (_tp("R28", "1"), _tp("R28", "2")), (_tp("R29", "1"), _tp("R29", "2"))
_t("BUCK_FB", [r29[0], r28[1]], 0.25)
_ln("/BUCK_FB", [u7["5"], (r28[1][0], u7["5"][1]), r28[1]], 0.25)                    # FB east, then straight up into R28
g29 = (r29[1][0] - 1.25, Y_FB); _v("GND", g29); _t("GND", [r29[1], g29], 0.3)
_pad("R29", "2").SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
# 3V3: out of L1's pad 2 west, up the west edge, east along a run north of the FB row, up into J2's pad 1, on and
# down into R28's top (the divider senses the rail where J2 takes it)
X_W3, Y_3 = EDGE_KEEP + 0.9, Y_LAB - 2.9
_ln("+3V3", [(l1[1][0] - 2.0, l1[1][1]), (X_W3, l1[1][1]), (X_W3, Y_3), (r28[0][0], Y_3), r28[0]], 0.5, c=0.6)
_t("+3V3", [(j2["1"][0], Y_3), j2["1"]], 0.5)
assert Y_3 + 0.25 + 0.3 < r28[0][1] - 0.4 and l1[1][0] - 2.0 - 0.6 > X_W3, "3V3 run clear of R28 / L1"
# No signal on the main board's bottom layer (the phone's battery plate touches the
# board's back there; a scratch through the mask could short a track to it). B.Cu there is GND pour only;
# the pogo tongue's short runs from the pogo pads (on B.Cu by nature) are the exception.
#
# J3: Qwiic (JST SH, side entry) on the phone's bus at the board's west edge, its mouth at the edge for a
# slot in the cover's west wall. Pins north to south: 1 GND, 2 3V3, 3 SDA, 4 SCL, each entered straight from the east.
# SDA / SCL leave pins 26 / 27's inner ends north under the module (like VSYS), and run west in two rows between the SWD
# pads and the bottom-left alignment hole, out of the module's west end. SCL (pin 27, east) takes the upper row; seen from
# the connector the pair arrives mirrored, so SDA goes round the SCL pin (below). 3V3 comes down the west edge from U7's run. A stub of about 30 mm on
# each phone line, behind the tongue's TVS diodes like the rest of the bus.
AHB = (PICO_AT[0] - 23.5, PICO_AT[1] + 5.7)           # bottom-left alignment hole
WJ = 0.25                                             # phone lines >= 0.25 (REV 1: 0.2)
fq = board.FindFootprintByReference("J3")
for rot in (0, 90, 180, 270):
    fq.SetOrientationDegrees(rot)
    p1x, mpx = _tp("J3", "1")[0], [pcbnew.ToMM(q.GetPosition().x) - OX for q in fq.Pads() if q.GetNumber() == "MP"]
    if all(x_ < p1x - 2.0 for x_ in mpx):
        break
X_Q, Y_Q = 8.1, 118.5                                  # pad 1 (GND); the mouth faces west, at the board's edge
a_ = _tp("J3", "1"); fq.SetPosition(VECTOR2I(fq.GetPosition().x + MM(X_Q - a_[0]), fq.GetPosition().y + MM(Y_Q - a_[1])))
jq = {n: _tp("J3", n) for n in "1234"}
mpq = [(pcbnew.ToMM(q.GetPosition().x) - OX, pcbnew.ToMM(q.GetPosition().y) - OY) for q in fq.Pads() if q.GetNumber() == "MP"]
assert all(abs(jq[n][0] - X_Q) < 0.01 for n in "1234") and jq["1"][1] < jq["2"][1] < jq["3"][1] < jq["4"][1], "Qwiic pins 1-4 north to south"
assert min(m[0] for m in mpq) - 0.6 >= EDGE_KEEP + 0.3, "Qwiic mounting pads clear of the board edge"
for q in fq.Pads():
    if q.GetNumber() in ("1", "MP"):
        q.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
Y_SCL3, Y_SDA3 = 121.25 - SHIFT, 121.72 - SHIFT   # 0.47 apart: 0.25 lines, 0.22 between (REV 2; all the room the SWD pads and the hole leave)
assert Y_SCL3 - WJ / 2 - 0.25 > pk["D3"][1] + 0.8 and Y_SDA3 + WJ / 2 + 0.25 < AHB[1] - 1.1, "rows between the SWD pads and the hole"
# Columns west to east: 3V3, SCL, SDA. SCL turns into pin 4 from the east; SDA goes on south round pin 4's end and
# in under the connector's body into pin 3's front end (no crossover). About 5 mm longer than SCL.
X_3Q = 9.3
# REV 2: each line runs east out of J3 through a test pad (TP2 SCL, TP1 SDA: the Qwiic side, for
# jumper wires to the Pico) and a bridged jumper (JP4 SCL, JP5 SDA: cut both to take the Qwiic port off the phone's
# bus), then north in a short column and up its diagonal onto its row, landing where REV 1's did: west of the
# Pico's bottom-left alignment hole. SCL keeps pin 4's row; SDA goes round pin 4's end as before, on a row 2.7 mm
# further south (just north of the cover's hold-down pad). In the empty pour between J3 and SW1.
X_FQ = jq["3"][0] - 1.5                                  # SDA's way in: west of the pins' front ends
Y_QSCL, Y_QSDA = jq["4"][1], jq["4"][1] + 2.7
tq_scl, tq_sda = _tp("TP2", "1"), _tp("TP1", "1")
assert abs(tq_scl[1] - Y_QSCL) < 0.01 and abs(tq_sda[1] - Y_QSDA) < 0.01, "the test pads on their rows"
_put("JP4", "2", (tq_scl[0] + 2.6, Y_QSCL), "E"); _put("JP5", "2", (tq_sda[0] + 2.9, Y_QSDA), "E")   # Qwiic side west, clear of the pads' courtyards
jp4, jp5 = {n: _tp("JP4", n) for n in "12"}, {n: _tp("JP5", n) for n in "12"}
X_V1, X_V2 = 17.4, 18.0                                  # the columns: SCL's west of SDA's, west of the Pico's south pads
Y_K1 = Y_SCL3 + (19.35 - X_V1)                           # SCL's diagonal lands at x 19.35 (REV 1: 18.65)
Y_K2 = X_V1 + Y_K1 + 0.85 - X_V2                         # SDA's runs 0.6 mm (0.85 along x) beside it
_t("QW_SCL", [jq["4"], tq_scl, jp4["2"]], WJ)
_ln("/I2C_SCL", [pk["27"], (pk["27"][0], Y_SCL3), (X_V1 + Y_K1 - Y_SCL3, Y_SCL3), (X_V1, Y_K1), (X_V1, Y_QSCL), jp4["1"]], WJ)
_ln("/QW_SDA", [jq["3"], (X_FQ, jq["3"][1]), (X_FQ, Y_QSDA), tq_sda], WJ)
_t("QW_SDA", [tq_sda, jp5["2"]], WJ)
_ln("/I2C_SDA", [pk["26"], (pk["26"][0], Y_SDA3), (X_V2 + Y_K2 - Y_SDA3, Y_SDA3), (X_V2, Y_K2), (X_V2, Y_QSDA), jp5["1"]], WJ)
assert X_FQ - 0.1 - 0.3 > max(m[0] for m in mpq) + 0.9, "SDA's way in clear of the mounting pads"
assert jp4["1"][0] + 0.45 + 0.3 < X_V1 and jp5["1"][0] + 0.45 + 0.3 < X_V2, "the jumpers west of the columns"
assert Y_QSDA + WJ / 2 < 127.5 - 3.0, "SDA's row north of the cover's hold-down pad (mech/cover.py PADS)"
assert X_V2 + Y_K2 - Y_SDA3 < AHB[0] - 1.1 - 0.5, "the diagonals land west of the alignment hole"
for at, lab in (((jp4["1"][0] + 1.55, Y_QSCL), "JP4"), ((jp5["1"][0] + 1.55, Y_QSDA), "JP5")):
    t = pcbnew.PCB_TEXT(board); t.SetText(lab); t.SetLayer(pcbnew.F_SilkS); t.SetTextAngleDegrees(90)
    t.SetTextSize(VECTOR2I(MM(0.7), MM(SILK_H))); t.SetTextThickness(MM(SILK_W))
    X_, Y_ = T(*at); t.SetPosition(VECTOR2I(MM(X_), MM(Y_))); board.Add(t)
Y_3Q = 114.75
# REV 2 (review): straight down out of L1's pad 2, its centre, instead of round by the west edge (REV 1's route; the router
# had laid this one beside it as well): about 3 mm shorter and off the edge
tq3 = _tp("TP3", "1")                                                  # the 3V3 test pad beside the drop, fed straight from it
Y_3D = Y_3Q + 1.45 - (X_3Q - l1[1][0])                                  # REV 2 (review, 2026-12-09): one 45-degree step east, not two
_ln("+3V3", [l1[1], (l1[1][0], tq3[1]), (l1[1][0], Y_3D), (X_3Q, Y_3Q + 1.45), (X_3Q, jq["2"][1]), jq["2"]], 0.4, c=1.0)
_t("+3V3", [(l1[1][0], tq3[1]), tq3], 0.4)
assert Y_3D > tq3[1] + 0.2 and l1[1][0] - 0.2 - 0.3 > tq3[0] + 1.1 and tq3[0] - 1.1 > EDGE_KEEP + 0.5, "the 3V3 pad between the board edge and the drop"
_pad("TP4", "1").SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)          # the GND pad: solid into the top pour
assert X_3Q - l1[1][0] >= 1.0 + 1.45, "room on the run east for both corner cuts"
assert Y_3Q + 0.2 + 0.3 < min(m[1] for m in mpq) - 0.6, "3V3 clear of the mounting pad"
# right below the connector: SparkFun's Qwiic logo, 5 mm wide, their own KiCad artwork (lib/vendor; REV 2: in place of
# the word "QWIIC"; SparkFun allows it for boards with their connector, 3.3 V and pinout)
_qw = open(os.path.join(HERE, "..", "lib", "vendor", "sparkfun_qwiic_5mm.kicad_mod")).read()
QW_C = (jq["1"][0] - 2.0, max(m[1] for m in mpq) + 0.6 + 1.9)
_npoly = 0
for _blk in re.findall(r"\(fp_poly\s*\(pts(.*?)\)\s*\(stroke.*?\(layer \"F\.SilkS\"\)", _qw, re.S):
    _pts = [(float(a), float(b)) for a, b in re.findall(r"\(xy ([-\d.]+) ([-\d.]+)\)", _blk)]
    _ps = pcbnew.SHAPE_POLY_SET(); _ps.NewOutline()
    for (px_, py_) in _pts:
        X_, Y_ = T(QW_C[0] + px_, QW_C[1] + py_); _ps.Append(MM(X_), MM(Y_))
    _sh = pcbnew.PCB_SHAPE(board); _sh.SetShape(pcbnew.SHAPE_T_POLY); _sh.SetPolyShape(_ps); _sh.SetFilled(True); _sh.SetWidth(0)
    _sh.SetLayer(pcbnew.F_SilkS); board.Add(_sh); _npoly += 1
assert _npoly == 2, _npoly
assert QW_C[0] - 2.5 - 0.5 >= EDGE_KEEP - 0.05, "the Qwiic logo clear of the board edge"

# J7: the Pico's free ADC inputs GP26 / GP27 (pins 31 / 32) and GND (pin 33) on a 1x3 socket south of the Pico, one
# pitch east of the pins (SW2's pads are right under pin 31): each pin straight down out of its pad, 45 degrees one
# pitch east, straight into its socket pad; the three run parallel. Pins 1 / 3's pads south, pin 2's north, so the
# pin labels above (GP27 at pin 32's, 5V SENSE at pin 34's) end clear of them.
YJ7 = 128.9                                      # 0.9 further south than on REV 1: 3.75 mm from the pads, as J5 / J6 were; the rows below moved ROW_DY for it
_hdr("J7", "1", "3", -1, (pk["33"][0] + 2.54, YJ7), side="S")   # pin 1 (GND) east: JLC's socket turned, pins 1 / 3's pads south
j7 = {n: _tp("J7", n) for n in "123"}
assert j7["1"][1] > YJ7 > j7["2"][1] and j7["3"][0] < j7["2"][0] < j7["1"][0], "J7: GP26, GP27, GND west to east; pins 1 / 3's pads south, pin 2's north"
y_j7 = PICO_AT[1] + PAD_OUT + 0.6
for pin, jn, net, w in (("31", "3", "/GP26", 0.25), ("32", "2", "/GP27", 0.25)):   # J7's GND pad: into the pour (GP27's run to JP2 passes between pin 33 and it)
    assert abs(j7[jn][0] - pk[pin][0] - 2.54) < 0.01
    _ln(net, [pk[pin], (pk[pin][0], y_j7), (j7[jn][0], y_j7 + 2.54), j7[jn]], w)
for jn, lab in (("3", "GP26"), ("2", "GP27"), ("1", "GND")):              # labels below the socket, upright, reading up to it
    y_lab = max(_tp("J7", n)[1] for n in "13") + 0.95 + 0.3                  # 0.3 below its south pads' ends
    t = pcbnew.PCB_TEXT(board); t.SetText(lab); t.SetLayer(pcbnew.F_SilkS); t.SetTextAngleDegrees(90)
    t.SetTextSize(VECTOR2I(MM(0.8), MM(SILK_H))); t.SetTextThickness(MM(SILK_W)); t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_RIGHT)
    X_, Y_ = T(j7[jn][0], y_lab); t.SetPosition(VECTOR2I(MM(X_), MM(Y_))); board.Add(t)


# JP1 / JP2: solder jumpers, open as delivered, that put the phone's SDA / SCL on GP26 / GP27,
# so on J7 (an MCU wired to J7 instead of a Pico, or the Pico's second I2C block, I2C1, on the phone's bus).
# On the top layer only (the main board's bottom layer is GND), and SCL's row (y Y_SCL) lies between the Pico and
# SDA's all the way to the tongue, so the two reach their jumpers from different sides:
# - JP2 (GP27 / SCL) under pin 36, south of the sense line: GP27 leaves pin 32's side, comes down between pins 32
#   and 33 and runs east to it under the sense line; SCL drops from it straight onto the SCL row.
# - JP1 (GP26 / SDA) east of the sense divider: GP26 leaves pin 31's inner end, runs east under the module
#   (under mask, as VSYS / 3V3 do), comes down between pins 37 and 38, and SDA leaves the jumper south, turns west
#   between R23's pads, down between R24 and R23, under SCL's tongue via and into SDA's tongue via from below.
# (GP27's run east used to carry a meander matching SCL's length to SDA's; the hand touch-up of 2026-11-26
# took it out: at 100 kHz-1 MHz a few mm don't matter.)
def _plen(pts, c=0.4):
    q = _ch(pts, c)
    return sum(math.hypot(b_[0] - a_[0], b_[1] - a_[1]) for a_, b_ in zip(q, q[1:]))


WJ = 0.25                                                                        # phone lines >= 0.25
_put("JP1", "2", (64.3, 127.8), "S")                                             # GP26 north, SDA south
_put("JP2", "2", (59.0, 128.0), "S")                                             # GP27 north, SCL south
jp1, jp2 = {n: _tp("JP1", n) for n in "12"}, {n: _tp("JP2", n) for n in "12"}
r24b = _tp("R24", "2")
x_sd = (r24b[0] + 0.475 + r23a[0] - 0.475) / 2                                   # SDA between R24 and R23
y_sd = (r23b[1] + 0.4 + r23a[1] - 0.4) / 2                                       # ... and between R23's pads
assert r23a[0] - 0.475 - (x_sd + WJ / 2) >= 0.24 and y_sd - WJ / 2 - (r23b[1] + 0.4) >= 0.24, "SDA's room at R23"
sda_pts = [(X_SDA, Y_VSDA), (x_sd, Y_VSDA), (x_sd, y_sd), (jp1["1"][0], y_sd), jp1["1"]]   # east from the via
_ln("/I2C_SDA", sda_pts, WJ)
_vi("GND", (r24b[0] - 0.05, Y_V - 1.5))                                         # R24's GND pad is fenced in by SCL and SDA's loop now
x_37 = (pk["37"][0] + pk["38"][0]) / 2                                           # between pins 37 and 38
y_um = PICO_AT[1] + PAD_IN - 1.2                                                 # under the module, 1.2 inside the pads' inner ends
gp26_pts = [pk["31"], (pk["31"][0], y_um), (x_37, y_um), (x_37, ZB[1] + 0.2), (jp1["2"][0], ZB[1] + 0.2 + jp1["2"][0] - x_37), jp1["2"]]
_ln("/GP26", gp26_pts, WJ)
_ln("/I2C_SCL", [jp2["1"], (jp2["1"][0], Y_SCL)], WJ)                          # straight down onto the SCL row
# Both branches reach their Pico pin first and J7 hangs off the pin's outer end (the same
# topology on both, so SDA and SCL are alike both to the Pico and to the header). GP27 leaves pin 32's east side near
# its inner end, comes down the gap between pins 32 and 33, 45 degrees east alongside J7's stub, and east under the
# sense line to JP2 (touchup.py then cuts its corners).
x_g = (pk["32"][0] + pk["33"][0]) / 2                                            # the gap between pins 32 and 33
y_e = PICO_AT[1] + PAD_IN + 1.0                                                  # GP27 leaves pin 32 here, 1.0 in from its inner end
y_f = y_j7 + 0.67                                                                # under the sense line's run (y y_j7)
# the hand touch-up: GP27 leaves pin 32's side at its centre, down the gap, and along a row 3.4 mm north of JP2
x_g2, y_r = x_g - 0.08, jp2["2"][1] - 3.4
p32 = _tp("U1", "32")
HAND_CH.update({(round(x_g2, 2), round(p32[1], 2)): 0.205, (round(x_g2, 2), round(y_r, 2)): 2.08,
                (round(jp2["2"][0], 2), round(y_r, 2)): 2.7})
gp27_pts = [p32, (x_g2, p32[1]), (x_g2, y_r), (jp2["2"][0], y_r), jp2["2"]]
_ln("/GP27", gp27_pts, WJ, c=0.2)
scl_lane = [(X_SCL, Y_V), (X_SCL, Y_SCL + 0.4), (X_SCL - 0.4, Y_SCL), (jp2["1"][0], Y_SCL)]
l_sda = _plen(sda_pts) + 1.3 + _plen(gp26_pts)                                   # tongue via to pin 31 (through JP1)
l_scl = _plen(scl_lane) + _plen([jp2["1"], (jp2["1"][0], Y_SCL)]) + 1.3 + _plen(gp27_pts, 0.2)
print(f"JP1 / JP2: tongue to pin 31 / 32 {l_sda:.1f} / {l_scl:.1f} mm (before the touch-up)")
for at, lab in (((jp1["1"][0] + 1.95, (jp1["1"][1] + jp1["2"][1]) / 2), "JP1"), ((jp2["1"][0] + 1.85, (jp2["1"][1] + jp2["2"][1]) / 2), "JP2")):
    t = pcbnew.PCB_TEXT(board); t.SetText(lab); t.SetLayer(pcbnew.F_SilkS); t.SetTextAngleDegrees(90)
    t.SetTextSize(VECTOR2I(MM(0.8), MM(SILK_H))); t.SetTextThickness(MM(SILK_W))
    X_, Y_ = T(*at); t.SetPosition(VECTOR2I(MM(X_), MM(Y_))); board.Add(t)


# The cover's button (SW1) and light (D2 + R25) on GP16 / GP18 (pins 21 / 24, the west end of the Pico's south
# row), right below their pads, west of the SDA / SCL / INT legs, between the bottom soldering zone and the
# board's edge. Straight down out of each pad. GP17 (pin 22, under SW1) is left on its pad.
WB = 0.2
assert CONN["U1"]["21"] == "GP16" and CONN["U1"]["24"] == "GP18" and "22" not in CONN["U1"]
sw_pads = sorted(((pcbnew.ToMM(q.GetPosition().x) - OX, pcbnew.ToMM(q.GetPosition().y) - OY, q.GetNumber())
                  for q in board.FindFootprintByReference("SW1").Pads()), key=lambda t: (t[2], t[0]))
(s1w, s1e), (s2w, s2e) = [p_ for p_ in sw_pads if p_[2] == "1"], [p_ for p_ in sw_pads if p_[2] == "2"]
assert s1w[1] < s2w[1] and abs(s1w[1] - s1e[1]) < 0.01 and s1w[0] < pk["21"][0] < s1e[0], "SW1: GP16's pads north, GND's south, under pin 21"
_ln("/GP16", [pk["21"], (pk["21"][0], s1w[1])], WB)               # straight down out of pin 21, between SW1's pads
_ln("/GP16", [(s1w[0], s1w[1]), (pk["21"][0], s1w[1])], WB)       # to both GP16 pads (joined in the switch too),
_ln("/GP16", [(pk["21"][0], s1w[1]), (s1e[0], s1e[1])], WB)       # meeting at the down track's end
xl = pk["24"][0]
_put("R25", "1", (xl, ZB[1] + 0.95), "S")                          # GP18 north, LED_A south
x26 = (pk["25"][0] + pk["26"][0]) / 2                                # R26 (U8's enable pull-down, REV 2) between GP19's and SDA's drops
_put("R26", "2", (x26, ZB[1] + 0.95), "S")                          # INT_DRV north, GND south
r26d, r26g = _tp("R26", "2"), _tp("R26", "1")
_t("INT_DRV", [(pk["25"][0], r26d[1]), r26d], 0.2)                  # west onto GP19's drop
_v("GND", (x26, r26g[1] + 0.95)); _t("GND", [r26g, (x26, r26g[1] + 0.95)], 0.3)   # and a via into the pour
assert pk["25"][0] + 0.1 + 0.2 < x26 - 0.475 and x26 + 0.475 + 0.2 < pk["26"][0] - 0.1, "R26 between the two drops"
_put("D2", "2", (xl, _tp("R25", "2")[1] + 1.6), "E")               # below R25, lying east: anode west, cathode east (into the pour)
d2k, d2a = _tp("D2", "1"), _tp("D2", "2")
r25g, r25a = _tp("R25", "1"), _tp("R25", "2")
_pad("D2", "1").SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
_ln("/GP18", [pk["24"], r25g], WB)
_ln("/LED_A", [r25a, d2a], 0.3)
assert d2k[1] + 0.4 + 0.3 < BOT_Y and s2w[1] + SW_PAD[3] + 0.3 < BOT_Y, "button and LED inside the bottom edge"
# The reset button SW2: RUN (pin 30, the Pico's own pull-up) to GND, the same way as SW1
r_pads = sorted(((pcbnew.ToMM(q.GetPosition().x) - OX, pcbnew.ToMM(q.GetPosition().y) - OY, q.GetNumber())
                 for q in board.FindFootprintByReference("SW2").Pads()), key=lambda t: (t[2], t[0]))
(r1w, r1e), (r2w, r2e) = [p_ for p_ in r_pads if p_[2] == "1"], [p_ for p_ in r_pads if p_[2] == "2"]
assert CONN["U1"]["30"] == "RUN" and r1w[0] < pk["30"][0] < r1e[0] and r1w[1] < r2w[1], "SW2: RUN's pads north, under pin 30"
_ln("/RUN", [pk["30"], (pk["30"][0], r1w[1])], WB)
_ln("/RUN", [(r1w[0], r1w[1]), (pk["30"][0], r1w[1])], WB)
_ln("/RUN", [(pk["30"][0], r1w[1]), (r1e[0], r1e[1])], WB)
assert r1w[0] - SW_PAD[2] - 0.2 > pk["27"][0] + 0.125 and r2w[1] + SW_PAD[3] + 0.25 < Y_SCL - 0.125, "SW2 east of SCL's leg, above the SCL row"
# 100 nF across each button (REV 2, 2026-12-14; the toh-jig needed one across its reset): C11 in the gap between SW1
# and R25 / the LED, C10 between SCL's leg and SW2, each standing between its switch's two pad rows (signal north,
# GND south) with a short track to the switch's nearer pad of each row
def _btn_cap(ref, net, xc, sig_pad, gnd_pad):
    yc = (sig_pad[1] + gnd_pad[1]) / 2
    _put(ref, "1", (xc, yc - 0.775), "S")
    cs, cg = _tp(ref, "1"), _tp(ref, "2")
    assert abs(cs[0] - xc) < 1e-3 and abs(cg[1] - cs[1] - 1.55) < 1e-3, f"{ref}: 0603 pads 1.55 apart, standing"
    _ln(net, [(sig_pad[0], sig_pad[1]), (xc, sig_pad[1]), cs], WB)
    _ln("GND", [cg, (xc, gnd_pad[1]), (gnd_pad[0], gnd_pad[1])], 0.3)
    return cs, cg
X_C11 = (s1e[0] + SW_PAD[2] + xl - 0.4) / 2                           # midway between SW1's east pads and R25's
assert s1e[0] + SW_PAD[2] + 0.5 < X_C11 - 0.475 and X_C11 + 0.475 + 0.5 < xl - 0.4 - 0.1, "C11 clear of SW1's pads and R25 / GP18"
_btn_cap("C11", "/GP16", X_C11, s1e, s2e)
X_C10 = (pk["27"][0] + 0.15 + r1w[0] - SW_PAD[2]) / 2                # midway between SCL's leg and SW2's west pads
assert pk["27"][0] + 0.15 + 0.6 < X_C10 - 0.475 and X_C10 + 0.475 + 0.5 < r1w[0] - SW_PAD[2], "C10 clear of SCL's leg and SW2's pads"
_btn_cap("C10", "/RUN", X_C10, r1w, r2w)
# their labels, just south of each (ink only; the cover hides them, so they're for the bare board and the renders)
for lab, x_, y_ in (("GP16", pk["21"][0] + 1.27, s2w[1] + 0.875 + 0.15 + 0.15 + 0.75),    # below the switch's silk line (y +2.75)
                    ("RESET", (r2w[0] + r2e[0]) / 2, r2w[1] + 0.875 + 0.15 + 0.15 + 0.75),  # centred on SW2 (west of pin 30 since J7)
                    ("GP18", (d2k[0] + d2a[0]) / 2, d2k[1] + 0.75 + 0.15 + 0.15 + 0.75)):
    t = pcbnew.PCB_TEXT(board); t.SetText(lab); t.SetLayer(pcbnew.F_SilkS)
    t.SetTextSize(VECTOR2I(MM(SILK_H), MM(SILK_H))); t.SetTextThickness(MM(SILK_W))
    X_, Y_ = T(x_, y_); t.SetPosition(VECTOR2I(MM(X_), MM(Y_))); board.Add(t)
assert s1e[0] + SW_PAD[2] + 0.2 < xl - 0.5 and d2k[0] + 0.4 + 0.3 < pk["25"][0] - 0.075, "SW1, the LED, then INT's leg"
# (J3 is the Qwiic connector now: labelled QWIIC above)

# The south row's pins, labelled just south of their pads' outer ends, outside the module, so they read with the
# Pico fitted (they were under it). Upright, reading up to the pad. Pins 21 / 24 / 30 are
# labelled at their button / LED / reset button. (Without a Pico an external MCU wires in at the same pads: 25 INT,
# 26 SDA, 27 SCL, 23 / 28 GND; VSYS from J2.)
SOUTH_LABELS = {"22": "GP17", "23": "GND", "25": "INT", "26": "SDA", "27": "SCL", "28": "GND", "29": "GP22",
                "39": "VSYS"}   # pins 31-33 (to J7) and 34 (5V SENSE): leader lines instead, below   # as J2's pin 3
assert all(CONN["U1"][n] == "GND" for n, lab in SOUTH_LABELS.items() if lab == "GND") and \
    [CONN["U1"][n] for n in ("25", "26", "27", "34")] == ["INT_DRV", "I2C_SDA", "I2C_SCL", "P5V_SENSE"] and \
    not any(n in CONN["U1"] for n in ("22", "29")) and [CONN["U1"][n] for n in ("31", "32")] == ["GP26", "GP27"], "south labels match the pins"
assert CONN["U1"]["39"] == "VSYS"


# Leader lines instead of a second label: from a pin's pad end to what it drives, so J7's pins
# aren't named twice so close together. Pins 31-33 run to J7 (its labels are below it) in parallel 45-degree
# lines; pin 34 to its "5V SENSE" label; pins 21, 24 and 30 straight down to SW1, R25 (the LED) and SW2, whose
# labels (GP16, GP18, RESET) are below them.
def _sl(pts):
    for a_, b_ in zip(pts, pts[1:]):
        g = pcbnew.PCB_SHAPE(board); g.SetShape(pcbnew.SHAPE_T_SEGMENT); g.SetLayer(pcbnew.F_SilkS); g.SetWidth(MM(SILK_W))
        g.SetStart(VECTOR2I(*(MM(v) for v in T(*a_)))); g.SetEnd(VECTOR2I(*(MM(v) for v in T(*b_)))); board.Add(g)


y_ld = PICO_AT[1] + PAD_OUT + 0.35                                               # 0.35 below the pads' ends
for pin, jn in (("31", "3"), ("32", "2"), ("33", "1")):
    x0, x1 = pk[pin][0], j7[jn][0]
    y_end = j7["2"][1] - 0.95 - 0.25 if jn == "2" else YJ7 - 1.27 - 0.1             # pin 2's pad top, or the socket's body
    _sl([(x0, y_ld), (x1, y_ld + x1 - x0), (x1, max(y_end, y_ld + x1 - x0))])
x0 = pk["34"][0]
_sl([(x0, y_ld), (x0 + 2.54, y_ld + 2.54)])
t = pcbnew.PCB_TEXT(board); t.SetText("5V SENSE"); t.SetLayer(pcbnew.F_SilkS); t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
t.SetTextSize(VECTOR2I(MM(0.8), MM(SILK_H))); t.SetTextThickness(MM(SILK_W))
X_, Y_ = T(x0 + 2.54 + 0.35, y_ld + 2.54); t.SetPosition(VECTOR2I(MM(X_), MM(Y_))); board.Add(t)
sw1_top = (s1w[1] + s2w[1]) / 2 - 2.55                                          # the switches' 5.1 mm bodies
sw2_top = (r1w[1] + r2w[1]) / 2 - 2.55
_sl([(pk["21"][0], y_ld), (pk["21"][0], sw1_top - 0.1)])
_sl([(pk["30"][0], y_ld), (pk["30"][0], sw2_top - 0.1)])
_sl([(pk["24"][0], y_ld), (pk["24"][0], r25g[1] - 0.4 - 0.25)])
for n, lab in SOUTH_LABELS.items():
    at = _tp("U1", n)
    t = pcbnew.PCB_TEXT(board); t.SetText(lab); t.SetLayer(pcbnew.F_SilkS); t.SetTextAngleDegrees(90)
    t.SetTextSize(VECTOR2I(MM(0.8), MM(SILK_H))); t.SetTextThickness(MM(SILK_W))   # narrower letters (still 1 mm high): four fit above SW1 / SW2
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_RIGHT)
    X_, Y_ = T(at[0], PICO_AT[1] + PAD_OUT + 0.25); t.SetPosition(VECTOR2I(MM(X_), MM(Y_))); board.Add(t)

# Without a Pico, the footprint's own pads are where an external MCU wires in to be the TOH: pad 25 INT
# (U8's enable: high asserts INT; REV 1: low, through Q1), 26 SDA, 27 SCL, 23 GND (5V / 3V3 from J2). Labelled north of them, upright,
# on the board under where the module sits: visible when the Pico is left off (kept).
for n, lab in (("23", "GND"), ("25", "INT"), ("26", "SDA"), ("27", "SCL")):
    at = _tp("U1", n)
    t = pcbnew.PCB_TEXT(board); t.SetText(lab); t.SetLayer(pcbnew.F_SilkS); t.SetTextAngleDegrees(90)
    t.SetTextSize(VECTOR2I(MM(SILK_H), MM(SILK_H))); t.SetTextThickness(MM(SILK_W))
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    X_, Y_ = T(at[0], PICO_AT[1] + PAD_IN - 0.4); t.SetPosition(VECTOR2I(MM(X_), MM(Y_))); board.Add(t)

# J1: "SWD" west of it (Raspberry Pi's spec: mark what the 3-pin connector carries)
t = pcbnew.PCB_TEXT(board); t.SetText("SWD"); t.SetLayer(pcbnew.F_SilkS)
t.SetTextSize(VECTOR2I(MM(SILK_H), MM(SILK_H))); t.SetTextThickness(MM(SILK_W))
_mpt = min(pcbnew.ToMM(q.GetPosition().y) - OY for q in board.FindFootprintByReference("J1").Pads() if q.GetNumber() == "MP") - 0.6   # J1's top mounting pad's top
X_, Y_ = T(X_J1 + 1.3, _mpt - 0.4 - SILK_H / 2); t.SetPosition(VECTOR2I(MM(X_), MM(Y_))); board.Add(t)   # above it, centred (REV 2: the 3V3
                                                                                                         # drop to the Qwiic port runs west of its pins)

# labels, upright, in one line just north of the top pad row's outer ends (like a header's markings;
# ink only, so they may sit in the soldering zone):
# J2's pads, and the Pico's own GND pads on that row (pins 3, 8, 13, 18)
NORTH_LABELS = [(j2[n], lab) for n, lab in (("1", "3V3"), ("2", "GND"), ("3", "VSYS"))]   # VSYS, as the Pico's pin 39
NORTH_LABELS += [(_tp(*_hpin(int(n))), "GND") for n in ("3", "8", "13", "18")]                  # over their header pins (REV 2)
NORTH_LABELS += [(_tp(*_hpin(n)), CONN["U1"][str(n)]) for n in range(1, 21) if CONN["U1"][str(n)].startswith("GP")]   # GP0-GP15

assert all(CONN["U1"][n] == "GND" for n in ("3", "8", "13", "18"))
for at, lab in NORTH_LABELS:
    t = pcbnew.PCB_TEXT(board); t.SetText(lab); t.SetLayer(pcbnew.F_SilkS); t.SetTextAngleDegrees(90)
    t.SetTextSize(VECTOR2I(MM(0.8), MM(SILK_H))); t.SetTextThickness(MM(SILK_W))
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    X_, Y_ = T(at[0], Y_LAB); t.SetPosition(VECTOR2I(MM(X_), MM(Y_))); board.Add(t)

# Leader lines from the Pico's top pads to their labels (review, 2026-12-09: the Pico has no markings on top, and
# J6's labels sit one pitch west of their pins): one line per pin, from 0.35 below the label to 0.35 above the pad's
# end, straight for J5's pins and slanted one pitch for J6's, as their tracks jog; the south row's style.
Y_LL0, Y_LL1 = Y_LAB + 0.35, y_po - 0.35
assert Y_LL1 - Y_LL0 > 2.0, "room for the leader lines between the labels and the pads"
for n in range(1, 21):
    q, pp = _tp(*_hpin(n)), _tp("U1", str(n))
    _sl([(q[0], Y_LL0), (pp[0], Y_LL1)])

# Phone 5 V presence sense: R23 / R24 (10k / 10k) from +5V (the tongue's +5V run) to GP28 (pin 34),
# about 2.5 V while the phone supplies 5 V and 0 V when only USB powers the Pico (VSYS is diode-OR'd,
# so nothing else tells them apart). The firmware reports it; INT's safety is U8's (off unless GP19 drives it). The only place with
# +5V and room: just south of pins 37 (3V3_EN, unused) / 38 (GND), inside the bottom soldering zone,
# 0.8 mm past their pad ends. The sense line runs west just south of the pad ends, north of the I2C
# rows (SCL turns down at its tongue via, east of here), and up into pin 34.
# Both sit between SCL's turn down to its tongue via (x 60) and pin 38's pad, so pin 38 (GND) keeps
# its thermal spokes.
y_sn = PICO_AT[1] + PAD_OUT + 0.6
x34 = pk["34"][0]
assert y_sn + 0.075 + 0.15 < Y_SCL - 0.075, "sense line north of the SCL row"
_ln("/P5V_SENSE", [r23b, r24a, (r24a[0], y_sn), (x34, y_sn), pk["34"]], 0.15, c=0.2)   # straight up out of R24, west, up into pin 34

# fiducials (1 mm copper, 2 mm mask opening) in three corners;
# board-only, so they stay out of the BOM, the placement file and the schematic
for i, (fx, fy) in enumerate([(4.8, TOP + 2.0), (11.0, 134.2), (64.6, 152.6)], 1):   # clear of the soldering zones
    fd = load_fp("Fiducial:Fiducial_1mm_Mask2mm")
    fd.SetReference(f"FID{i}"); fd.SetBoardOnly(True); fd.SetExcludedFromBOM(True); fd.SetExcludedFromPosFiles(True)
    fd.Reference().SetVisible(False); fd.Value().SetVisible(False)
    X_, Y_ = T(fx, fy); fd.SetPosition(VECTOR2I(MM(X_), MM(Y_))); board.Add(fd)

# JLC tooling holes for PCB assembly (Economic PCBA): 1.152 mm non-plated, 0.148 mm mask expansion,
# as far apart as the board allows, clear of copper. Without them JLC adds its own wherever it
# decides. JLC asks for two or three, in opposite corners: one in the screw lobe bottom right (bare by design: no
# pour, tracks or vias) and one at the top left. REV 1 had a third by MH1, bottom left: it looked like a second
# screw hole there (first boards), so REV 2 drops it.
# https://jlcpcb.com/help/article/How-to-add-tooling-holes-for-PCB-assembly-order
TOOLING = [(SCREWS[3][0] - 2.85, SCREWS[3][1]), (4.8, TOP + 5.0)]   # TH1 in the lobe, TH2 top-left, below FID1 (the header row fills the top edge)
for i, (hx_, hy_) in enumerate(TOOLING, 1):
    th = load_fp(f"{LIB}:JLC_ToolingHole_1.152mm")          # board-only, no BOM / placement entry
    th.SetReference(f"TH{i}")
    X_, Y_ = T(hx_, hy_); th.SetPosition(VECTOR2I(MM(X_), MM(Y_))); board.Add(th)

# ---------------------------------------------------------------- outline and mechanical
def seg(a, b, layer, w=0.1):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(VECTOR2I(MM(a[0]), MM(a[1]))); s.SetEnd(VECTOR2I(MM(b[0]), MM(b[1])))
    s.SetLayer(layer); s.SetWidth(MM(w)); board.Add(s)


def poly(pts, layer, w=0.1):
    for a, b in zip(pts, pts[1:] + pts[:1]):
        seg(T(*a), T(*b), layer, w)


def circle(cx, cy, r, layer, w=0.1):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_CIRCLE)
    X, Y = T(cx, cy); s.SetCenter(VECTOR2I(MM(X), MM(Y))); s.SetEnd(VECTOR2I(MM(X + r), MM(Y)))
    s.SetLayer(layer); s.SetWidth(MM(w)); board.Add(s)


def text(t, x, y, size=1.0, layer=pcbnew.F_SilkS, mirror=False, width=None):
    tx = pcbnew.PCB_TEXT(board); tx.SetText(t); X, Y = T(x, y); tx.SetPosition(VECTOR2I(MM(X), MM(Y)))
    tx.SetLayer(layer); tx.SetTextSize(VECTOR2I(MM(width or size), MM(size))); tx.SetTextThickness(MM(max(SILK_W, size * 0.15)))
    tx.SetMirrored(mirror); board.Add(tx)


# Outline: the main board (y TOP .. BOT_Y: from the socket's top to just below its bottom), a tongue
# down to the pogo pads and a round lobe round the bottom-right screw insert. The bottom-left insert's hole (MH1) is drilled near the main board's bottom-left corner, the lobe's (MH2) in the lobe.
import math
x0, x1, y1 = EDGE_KEEP, PHONE_W - EDGE_KEEP, PHONE_H - EDGE_KEEP
TAB_R = 2.5
CORNER_R = 1.0                                  # board outline corner radius


def _poly_set(pts):
    ps = pcbnew.SHAPE_POLY_SET(); ps.NewOutline()
    for (x, y) in pts:
        X, Y = T(x, y); ps.Append(MM(X), MM(Y))
    return ps


def _disc(cx, cy, r, n=64):
    return _poly_set([(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)])


outline = _poly_set([(x0, TOP), (x1, TOP), (x1, BOT_Y), (x0, BOT_Y)])
brx, bry = SCREWS[3]
for part in (_poly_set([(TONGUE[0], BOT_Y - 1.0), (TONGUE[1], BOT_Y - 1.0), (TONGUE[1], y1), (TONGUE[0], y1)]),
             _poly_set([(TONGUE[1] - 1.0, BOT_Y - 1.0), (TONGUE_E, BOT_Y - 1.0), (TONGUE_E, TONGUE_EY), (TONGUE[1] - 1.0, TONGUE_EY)]),
             _disc(brx, bry, TAB_R),
             _poly_set([(TONGUE[1] - 1.0, bry - TAB_R), (brx, bry - TAB_R), (brx, bry + TAB_R), (TONGUE[1] - 1.0, bry + TAB_R)])):
    outline.BooleanAdd(part)
assert outline.OutlineCount() == 1 and outline.HoleCount(0) == 0
outline = outline.Fillet(MM(CORNER_R), MM(0.005))   # rounded corners (no sharp board corners)
o = outline.Outline(0)
poly([(pcbnew.ToMM(o.CPoint(i).x) - OX, pcbnew.ToMM(o.CPoint(i).y) - OY) for i in range(o.PointCount())], pcbnew.Edge_Cuts)
for i, (x, y) in enumerate(SCREWS_ON_BOARD, 1):                # M1.4 clearance holes, drilled (not milled outline circles)
    mh = load_fp(f"{LIB}:MountingHole_1.6mm_M1.4"); mh.SetReference(f"MH{i}")
    X_, Y_ = T(x, y); mh.SetPosition(VECTOR2I(MM(X_), MM(Y_))); board.Add(mh)
    ring = pcbnew.PCB_SHAPE(board); ring.SetShape(pcbnew.SHAPE_T_CIRCLE); ring.SetLayer(pcbnew.F_SilkS)   # REV 2: a ring
    ring.SetCenter(VECTOR2I(MM(X_), MM(Y_))); ring.SetEnd(VECTOR2I(MM(X_ + 1.5), MM(Y_)))                 # on the front, so the screw
    ring.SetWidth(MM(SILK_W)); board.Add(ring)                                                            # holes stand out
poly([(0, 0), (PHONE_W, 0), (PHONE_W, PHONE_H), (0, PHONE_H)], pcbnew.Dwgs_User, 0.2)
for (ya, yb_), lab in ((SWITCH_Y, "privacy switch"), (BUTTONS_Y, "buttons")):   # side-wall features, for reference
    xs = PHONE_W if lab == "privacy switch" else 0.0
    seg(T(xs, ya), T(xs, yb_), pcbnew.Dwgs_User, 0.6)

# The tongue below the main board carries only the pogo lines: no GND pour there, so no extra
# ground copper sits over the phone's bottom antennas (tracks are allowed; the router may use it).
# The screw lobe is bare: no pour, tracks or vias.
for name, (ax0, ay0, ax1, ay1), tracks in (("pogo tongue", (TONGUE[0] - 1.0, BOT_Y, TONGUE_E + 0.5, y1 + 1.0), False),
                                          ("screw lobe", (TONGUE[1] + 0.5, bry - TAB_R - 1.0, brx + TAB_R + 1.0, bry + TAB_R + 1.0), True)):
    ka = pcbnew.ZONE(board); ka.SetIsRuleArea(True); ka.SetLayerSet(pcbnew.LSET.AllCuMask()); ka.SetZoneName(name)
    ka.SetDoNotAllowZoneFills(True); ka.SetDoNotAllowTracks(tracks); ka.SetDoNotAllowVias(tracks)
    ka.SetDoNotAllowPads(False); ka.SetDoNotAllowFootprints(False)
    ol = ka.Outline(); ol.NewOutline()
    for (x, y) in [(ax0, ay0), (ax1, ay0), (ax1, ay1), (ax0, ay1)]:
        X, Y = T(x, y); ol.Append(MM(X), MM(Y))
    board.Add(ka)

# MH1, the screw hole in the main board's bottom-left corner: bare board round it, no pour, tracks or vias (
# REV 2 review: better than tying the screw to GND, like MH2's lobe), 2.5 mm round its centre: the printed cover's
# 3.6 mm boss (mech/cover.py BOSS_D) and 0.7 mm more.
MH1_BARE = 2.5
ka = pcbnew.ZONE(board); ka.SetIsRuleArea(True); ka.SetLayerSet(pcbnew.LSET.AllCuMask()); ka.SetZoneName("MH1 bare")
ka.SetDoNotAllowZoneFills(True); ka.SetDoNotAllowTracks(True); ka.SetDoNotAllowVias(True)
ka.SetDoNotAllowPads(False); ka.SetDoNotAllowFootprints(False)
ol = ka.Outline(); ol.NewOutline()
for k_ in range(48):
    X, Y = T(SCREWS[2][0] + MH1_BARE * math.cos(2 * math.pi * k_ / 48), SCREWS[2][1] + MH1_BARE * math.sin(2 * math.pi * k_ / 48))
    ol.Append(MM(X), MM(Y))
board.Add(ka)

# No prototyping grid (toh-pico2-dev2 had a 24 x 7 SMD pad grid here, removed 2026-11-16): the top
# strip is bare, GND-poured board.

# the Pico's soldering zones: no vias (the stitching keeps out too); tracks into the pads and the GND
# pour are allowed. Parts are kept out by placement (asserts above).
for name, (zy0, zy1) in (("Pico solder zone top", ZT), ("Pico solder zone bottom", ZB)):
    ka = pcbnew.ZONE(board); ka.SetIsRuleArea(True); ka.SetLayerSet(pcbnew.LSET.AllCuMask()); ka.SetZoneName(name)
    ka.SetDoNotAllowZoneFills(False); ka.SetDoNotAllowTracks(False); ka.SetDoNotAllowVias(True)
    ka.SetDoNotAllowPads(False); ka.SetDoNotAllowFootprints(False)
    ol = ka.Outline(); ol.NewOutline()
    for (x, y) in [(ZX[0], zy0), (ZX[1], zy0), (ZX[1], zy1), (ZX[0], zy1)]:
        X, Y = T(x, y); ol.Append(MM(X), MM(Y))
    board.Add(ka)

# board texts on the back, under the Pico (the top strip they sat on is gone)
from design import BOARD_REV
# the model and revision (the model line replaces "TOH DEVKIT ± PICO 2 - JP2601 - REV n")
text(f"Model: JP2026-TOH-DEVKIT REV {BOARD_REV}", 47.0, 116.0 - SHIFT, SILK_H, pcbnew.B_SilkS, True)   # on the back, under the Pico (with or without it)
for k_, line_ in enumerate(("Solder JP1 to connect TOH SDA to GP26", "Solder JP2 to connect TOH SCL to GP27",   # the front says only JP1 / JP2 / JP4 / JP5
                            "Cut JP4 & JP5 to take Qwiic off TOH I2C", "Cut JP3 to take TOH memory off TOH I2C")):
    text(line_, 47.0, 116.0 - SHIFT + 2.2 + 1.7 * k_, SILK_H, pcbnew.B_SilkS, True)   # centred, like the rest of the back

# The Jolla logo on the back, from jolla.com's logo PNG via generator/logo.py
# (lib/jolla_logo_runs.json: runs of dark cells). The runs are merged into one filled shape on B.SilkS,
# mirrored so it reads from the back, in the via-free patch south-west of the Pico.
LOGO_W, LOGO_C = 14.0, (47.0, 100.8)          # REV 2 (review, 2026-12-09): centred above the text block (was beside it, at (30.2, 121.0))
# what the board is for, along the back's bottom edge (bottom, not top), centred under the
# logo and the text block (x LOGO_C[0]), between the two rows of stitching vias there (y BOT_Y - 7.5 and BOT_Y - 1.5)
text("Made for Jolla Phone (2026)", LOGO_C[0], BOT_Y - 4.5, SILK_H, pcbnew.B_SilkS, True)
# below the jumper notes, evenly spaced down to "Made for Jolla Phone (2026)": the purpose, then
# the documentation link just above the stitching-via row (0.4 clear of its 0.6 mm vias), centred like the rest
Y_DOC = BOT_Y - 7.5 - 0.3 - 0.4 - SILK_H / 2
Y_DEV = Y_DOC - (BOT_Y - 4.5 - Y_DOC)
assert Y_DEV - SILK_H > 116.0 - SHIFT + 2.2 + 1.7 * 3 + 1.5, "a clear gap between the jumper notes and the purpose line"
text("FOR DEVELOPMENT PURPOSES", LOGO_C[0], Y_DEV, SILK_H, pcbnew.B_SilkS, True)
text("Documentation: jolla.com/jp2026-toh-devkit", LOGO_C[0], Y_DOC, SILK_H, pcbnew.B_SilkS, True)
_lj = json.load(open(os.path.join(HERE, "..", "lib", "jolla_logo_runs.json")))
_cell = LOGO_W / _lj["cols"]
_lh = _cell * _lj["rows"]
_ps = pcbnew.SHAPE_POLY_SET()
for (ry, rx0, rx1) in _lj["runs"]:
    x0_, x1_ = LOGO_C[0] + LOGO_W / 2 - rx1 * _cell, LOGO_C[0] + LOGO_W / 2 - rx0 * _cell   # mirrored (read from the back)
    y0_, y1_ = LOGO_C[1] - _lh / 2 + ry * _cell - 0.002, LOGO_C[1] - _lh / 2 + (ry + 1) * _cell + 0.002
    _ps.NewOutline()
    for (px_, py_) in ((x0_, y0_), (x1_, y0_), (x1_, y1_), (x0_, y1_)):
        X_, Y_ = T(px_, py_); _ps.Append(MM(X_), MM(Y_))
_ps.Simplify()
_ps.Fracture()
for _i in range(_ps.OutlineCount()):
    _sh = pcbnew.PCB_SHAPE(board); _sh.SetShape(pcbnew.SHAPE_T_POLY)
    _one = pcbnew.SHAPE_POLY_SET(); _one.AddOutline(_ps.Outline(_i))
    _sh.SetPolyShape(_one); _sh.SetFilled(True); _sh.SetWidth(0); _sh.SetLayer(pcbnew.B_SilkS); board.Add(_sh)

# the ESD-sensitive symbol (ANSI/ESD S8.1: hand in a triangle, struck through) on the back, from
# KiCad's own Symbol library, mirrored so it reads from the back, level with "FOR DEVELOPMENT PURPOSES" and beside the
# text column, in the via-free patch between the Pico's south-west hole and the stitching vias at y 128
ESD_C = (17.5, Y_DEV)
_esd = pcbnew.FootprintLoad(f"{STOCK}/Symbol.pretty", "ESD-Logo_8.9x8mm_SilkScreen")
for _g in _esd.GraphicalItems():
    if _g.GetLayer() != pcbnew.F_SilkS or _g.GetShape() != pcbnew.SHAPE_T_POLY:
        continue
    _src = _g.GetPolyShape(); _dst = pcbnew.SHAPE_POLY_SET()
    for _i in range(_src.OutlineCount()):
        _o = _src.Outline(_i); _dst.NewOutline()
        for _k in range(_o.PointCount()):
            _p = _o.CPoint(_k)
            X_, Y_ = T(ESD_C[0] - pcbnew.ToMM(_p.x), ESD_C[1] + pcbnew.ToMM(_p.y))   # mirrored (read from the back)
            _dst.Append(MM(X_), MM(Y_))
        assert _src.HoleCount(_i) == 0, "KiCad's ESD logo outlines carry no holes"
    _sh = pcbnew.PCB_SHAPE(board); _sh.SetShape(pcbnew.SHAPE_T_POLY)
    _sh.SetPolyShape(_dst); _sh.SetFilled(True); _sh.SetWidth(0); _sh.SetLayer(pcbnew.B_SilkS); board.Add(_sh)

# and a small one on the front above "TOH DEVKIT" (REV 2), not mirrored, between it and the Qwiic
# test pads' labels
LOGO_FW, LOGO_FC = 3.8, (13.5, 128.6)
_cf = LOGO_FW / _lj["cols"]; _lhf = _cf * _lj["rows"]
assert LOGO_FC[1] + _lhf / 2 + 0.25 < 130.9 - SILK_H / 2 and LOGO_FC[1] - _lhf / 2 > 124.2 + 2.0 + SILK_H / 2 + 0.2, "front logo between QW SDA's label and TOH DEVKIT"
_ps = pcbnew.SHAPE_POLY_SET()
for (ry, rx0, rx1) in _lj["runs"]:
    x0_, x1_ = LOGO_FC[0] - LOGO_FW / 2 + rx0 * _cf, LOGO_FC[0] - LOGO_FW / 2 + rx1 * _cf
    y0_, y1_ = LOGO_FC[1] - _lhf / 2 + ry * _cf - 0.002, LOGO_FC[1] - _lhf / 2 + (ry + 1) * _cf + 0.002
    _ps.NewOutline()
    for (px_, py_) in ((x0_, y0_), (x1_, y0_), (x1_, y1_), (x0_, y1_)):
        X_, Y_ = T(px_, py_); _ps.Append(MM(X_), MM(Y_))
_ps.Simplify()
_ps.Fracture()
for _i in range(_ps.OutlineCount()):
    _sh = pcbnew.PCB_SHAPE(board); _sh.SetShape(pcbnew.SHAPE_T_POLY)
    _one = pcbnew.SHAPE_POLY_SET(); _one.AddOutline(_ps.Outline(_i))
    _sh.SetPolyShape(_one); _sh.SetFilled(True); _sh.SetWidth(0); _sh.SetLayer(pcbnew.F_SilkS); board.Add(_sh)

# The TOH connector's pin names on the back, next to the pads (like a name beside each pad, not a
# separate map). Seen from the back, as printed (mirrored): the top row (pins 1, 3, 5, 7) gets its names above, past the
# shunt vias that sit 1.55 mm above the pads; the bottom row (pins 2, 4, 6) below, and pin 7, which has no pad under it,
# takes its name in that empty slot. 1.0 mm letters on the pads' 2.9 mm pitch: the longest name (3 letters, 2.3 mm)
# leaves a 0.6 mm gap to its neighbour.
POGO_LABELS = {"CHG_IN": "CHG", "GND": "GND", "TOH_ID": "ID", "TOH_INT": "INT", "I2C_SCL": "SCL", "I2C_SDA": "SDA", "+5V": "5V"}
NAME_H, NAME_W = 1.0, 0.8                              # JLC's minimum text height; the ink is 1.15 mm tall (measured)
NAME_ABOVE = 3.15                                      # from the top row's centre: the ink's bottom 0.18 above CHG's two side vias (1.55 + 0.55
                                                       # above the pad, ring 0.3), so "CHG" isn't printed over their holes; the row stays level
NAME_BELOW = 1.78                                      # from the bottom row's centre: the ink's top 0.16 below the pad's edge, its bottom 0.2 above the board's (rule exception, see the .kicad_dru)
for pin_ in range(1, 8):
    pad_ = P[str(pin_)]
    if pin_ % 2:                                         # (REV 2 review, 2026-12-09: 5V too, not in the empty slot below it)                                       # odd pins: top row, name above
        at_ = (pad_[0], pad_[1] - NAME_ABOVE)
    else:                                                # even pins: bottom row, name below
        at_ = (pad_[0], pad_[1] + NAME_BELOW)
    text(POGO_LABELS[CONN["J10"][str(pin_)]], at_[0], at_[1], NAME_H, pcbnew.B_SilkS, True, width=NAME_W)
assert [P[str(n)][0] < P[str(n + 2)][0] for n in (1, 3, 5)] == [True] * 3 and P["2"][1] > P["1"][1], "pin names: pads' order"

# what the board is, on the top too (if there's room): the bare corner south-west of SW1, under the cover
text("TOH DEVKIT", 13.5, 130.9, SILK_H)                 # the revision is on the back only

# Every part in design.py must be on the board: a part with no position here (POS, or placed by hand
# above) would otherwise just be missing, and only show up later as DRC parity errors.
_unplaced = sorted(r for r in PARTS if board.FindFootprintByReference(r) is None)
assert not _unplaced, f"parts in design.py with no position in gen_pcb.py (add them to POS): {_unplaced}"

# Room for the soldering iron (soldering the first boards: the iron hit the sockets, the
# reset button and the SWD connector): no part's courtyard within SOLDER_ZONE of any of the Pico's pads. The one
# exception is J1, the SWD connector beside the debug pads (about 2 mm: "a bit close", but it soldered fine with care).
IRON_EXCEPT = {"J1"}
def _gap(a, c):
    dx = max(c.GetX() - a.GetRight(), a.GetX() - c.GetRight(), 0); dy = max(c.GetY() - a.GetBottom(), a.GetY() - c.GetBottom(), 0)
    return pcbnew.ToMM(int((dx * dx + dy * dy) ** 0.5))
_u1_pads = [q.GetBoundingBox() for q in board.FindFootprintByReference("U1").Pads()]
_iron = sorted((min(_gap(p, f.GetCourtyard(pcbnew.F_CrtYd).BBox()) for p in _u1_pads), f.GetReference())
               for f in board.GetFootprints() if f.GetReference() != "U1" and f.GetCourtyard(pcbnew.F_CrtYd).OutlineCount())
print("iron room (Pico pad to courtyard):", ", ".join(f"{r} {d:.2f}" for d, r in _iron[:6]))
_tight = [(r, round(d, 2)) for d, r in _iron if d < SOLDER_ZONE - 0.005 and r not in IRON_EXCEPT]
assert not _tight, f"parts within {SOLDER_ZONE} mm of the Pico's pads (no room for the iron): {_tight}"

# REV 2 (review, 2026-12-09): every vertical text on the front turned 180 degrees in place, to read like the Pico 2's own
# (top to bottom): the same box, centre kept, so nothing else moves
def _turn(t_):
    c0 = t_.GetEffectiveTextShape().BBox().Centre()
    t_.SetTextAngleDegrees(270)
    c1 = t_.GetEffectiveTextShape().BBox().Centre()
    t_.Move(VECTOR2I(c0.x - c1.x, c0.y - c1.y))
_texts = [d for d in board.GetDrawings() if d.Type() == pcbnew.PCB_TEXT_T]
_texts += [f.Reference() for f in board.GetFootprints()] + [f.Value() for f in board.GetFootprints()]
for t_ in _texts:
    if t_.GetLayer() == pcbnew.F_SilkS and t_.IsVisible() and abs(t_.GetTextAngleDegrees() - 90) < 0.1:
        _turn(t_)
pcbnew.SaveBoard(f"{OUT}/{PROJECT}.kicad_pcb", board)
import shutil; shutil.copyfile(f"{_WORK}/new_board.kicad_dru", f"{OUT}/{PROJECT}.kicad_dru")
# A3 sheet: on A4 the board (TOH coords + 100) ran off the bottom; pcbnew's Python can't set it
_pf = f"{OUT}/{PROJECT}.kicad_pcb"
_txt = open(_pf).read()
_txt = _txt.replace('(paper "A4")', '(paper "A3")', 1)
# Board stack-up as ordered (docs/ORDERING.md): 2 layers, 1.0 mm FR-4, 1 oz copper, green mask, white
# silkscreen, lead-free HASL. pcbnew's Python doesn't expose the stack-up, so it goes into the file;
# the 3D renders use its colours (build.sh --use-board-stackup-colors), so the pads look tinned, not gold.
_stackup = """		(stackup
			(layer "F.SilkS" (type "Top Silk Screen") (color "White"))
			(layer "F.Paste" (type "Top Solder Paste"))
			(layer "F.Mask" (type "Top Solder Mask") (color "Green") (thickness 0.01))
			(layer "F.Cu" (type "copper") (thickness 0.035))
			(layer "dielectric 1" (type "core") (color "FR4 natural") (thickness 0.91) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
			(layer "B.Cu" (type "copper") (thickness 0.035))
			(layer "B.Mask" (type "Bottom Solder Mask") (color "Green") (thickness 0.01))
			(layer "B.Paste" (type "Bottom Solder Paste"))
			(layer "B.SilkS" (type "Bottom Silk Screen") (color "White"))
			(copper_finish "HAL lead-free")
			(dielectric_constraints no)
		)
"""
assert _txt.count("\t(setup\n") == 1 and "(stackup" not in _txt
_txt = _txt.replace("\t(setup\n", "\t(setup\n" + _stackup, 1)
open(_pf, "w").write(_txt)
print("pcb saved", len(board.GetFootprints()), "footprints", len(nets), "nets")
