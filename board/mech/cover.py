"""Parametric 3D-printable cover for The Other Half devkit board (optional; the kit ships without one).

Builds the cover from the same TOH numbers as generator/gen_pcb.py and writes
  cover.step  - for KiCad's 3D view (footprint COVER1, board-only) and any CAD tool
  cover.stl   - for printing (print it upside down: top plate on the bed)

Coordinates: TOH coordinates (phone seen from behind, origin top-left, mm), model y = -y.
z = 0 is the top of the PCB (KiCad's model origin for a top-side footprint); the phone back
is at z = -T_PCB.

Needs OpenCascade's Python bindings: pip install cadquery-ocp
Usage: python3 cover.py   (writes next to this file)
"""
import math, os
from OCP.gp import gp_Pnt, gp_Vec, gp_Ax2, gp_Dir
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism, BRepPrimAPI_MakeCylinder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.STEPControl import STEPControl_Writer, STEPControl_AsIs
from OCP.StlAPI import StlAPI_Writer

# ---------------------------------------------------------------- parameters (mm)
T_PCB = 1.6            # board thickness (1.6 mm FR-4, as ordered)
H_PARTS = 3.8          # tallest part above the board: the Pico 2 (1.0 mm module + its USB receptacle, 3.7 mm)
GAP = 0.3              # air between the tallest part and the plate
PLATE = 1.0            # top plate thickness
CLR = 0.3              # board edge to wall clearance
HOLD_DOWN = True       # pads pressing on the bare board, and posts on the pogo tongue
USB_SLOT = 12.0        # width (y) of the slot through the right wall for a micro-USB plug and its overmould
SCREW_HOLE = 1.6       # M1.4 clearance
SCREW_HEAD = 2.8       # counterbore diameter for the screw head
HEAD_DEPTH = 1.6       # counterbore depth: floor 5.1 mm above the phone back, so an M1.4 x 7 screw puts 1.9 mm into the 2 mm insert
BOSS_D = 3.6           # screw boss diameter

# ---------------------------------------------------------------- TOH geometry (keep in sync with gen_pcb.py)
PHONE_W, PHONE_H = 74.0, 157.0
EDGE_KEEP = 3.0
CAMERA = (5.75, 5.2, 23.75, 40.2)
SENSOR = (29.25, 22.65, 2.5)
SCREWS = [(4.05, 11.45), (57.50, 11.00), (7.50, 133.45), (70.45, 148.90)]
ON_BOARD = [False, False, True, True]          # does the board lie under the screw (else: phone back)
                                               # (bottom left: board corner; bottom right: the board's lobe)
PICO_Y = 109.5                                 # the Pico's long axis (gen_pcb.py PICO_AT); its USB end is at the right edge
PADS = [(5.0, 127.5)]   # hold-down pad on the bare board, south of J3 (Qwiic)
PAD_HW = (2.0, 3.0)     # its half size: 4 x 6 mm, clear of GP16-18's tracks up the board's west side (x 8.0-9.2)
RIB = (8.0, 83.2, 66.0, 84.2)                  # hold-down rib along the board's top edge (gen_pcb.py TOP 82.9; REV 2: 1.3 further north)
TAB_R = 2.5                                    # the board's lobe round the bottom-right screw (gen_pcb.py)
POSTS = [(53.1, 146.2), (64.9, 146.1)]         # hold-down posts on the pogo tongue, just above the pogo pads, clear of its parts (gen_pcb.py)
# 2.54 mm SMD female headers (5 mm tall since REV 2, facing up; REV 1's were 8.5): first and last pin centres
# (gen_pcb.py). They reach into the plate, so the plate has a window round each (body + HDR_CLR); their tops end
# flush with it (TOP 5.1): jumper wires plug in with the cover on.
HEADERS = [((8.57, 87.3), (13.65, 87.3)),         # J2 3V3 / GND / VSYS
           ((18.73, 87.3), (69.53, 87.3)),        # J6 / J5 north of the Pico's pin labels (pins 20 .. 1). REV 2 (1.3 further north): one 2.54 grid
                                                  # with J2, one position empty between J2 / J6 and J6 / J5 (a 1x25 header fits all three)
           ((49.21, 128.9), (54.29, 128.9))]      # J7 GP26 / GP27 / GND, south of the Pico (0.9 further south than REV 1)
HDR_CLR = 0.3
SWD_JST = (11.7, 109.5, 2.5, 3.1)   # J1, the 3-pin JST debug socket (top entry): centre x, y and the window's half size
QWIIC_Y, QWIIC_SLOT = 119.0, 7.0   # J3, the Qwiic connector at the board's west edge (gen_pcb.py): a slot through the west wall
# the cover's own button and light (gen_pcb.py SW1, D2) under pins 21 / 24, and the Pico's reset (SW2) under
# pin 30, south of the Pico: a round window over each switch, with a printed plunger in it (the switches are flat,
# 1.5 mm, since REV 2),
# a small one over the LED, and a hole over the Pico's own BOOTSEL plunger (3.5 mm high, under the plate:
# press it with a pen tip). Hold BOOTSEL, tap reset: the Pico restarts into its USB bootloader, cover on.
BUTTONS = [(22.54, 128.05, 1.7), (42.5, 128.05, 1.7)]   # x, y, window radius: SW1, SW2 (gen_pcb.py SW_DY)
SW_H = 1.5             # the switches' height (actuator top above the board)
PLUNGER_R = 1.45       # plunger stem radius: 0.25 mm play in the window
COLLAR_R, COLLAR_H = 2.4, 0.6   # its collar, under the plate: it can't come out upwards
PLUNGER_OUT = 1.0      # how far the stem stands above the plate
LIGHTS = [(29.68, 129.2, 1.0)]
BOOTSEL = [(58.9, 106.0, 1.6)]                   # KiCad's Pico model: plunger at (-3.5, 13.5) from the module centre


TOP = H_PARTS + GAP + PLATE                    # cover top above the board top
CEIL = H_PARTS + GAP                           # underside of the plate
BOT = -T_PCB                                   # phone back


def prism(pts, z0, z1):
    """Extrude a polygon given in TOH coordinates between z0 and z1."""
    poly = BRepBuilderAPI_MakePolygon()
    for (x, y) in pts:
        poly.Add(gp_Pnt(x, -y, z0))
    poly.Close()
    face = BRepBuilderAPI_MakeFace(poly.Wire()).Face()
    return BRepPrimAPI_MakePrism(face, gp_Vec(0, 0, z1 - z0)).Shape()


def box(x0, y0, x1, y1, z0, z1):
    return prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1)


def cyl(x, y, r, z0, z1):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, -y, z0), gp_Dir(0, 0, 1)), r, z1 - z0).Shape()


def cut(a, b):
    return BRepAlgoAPI_Cut(a, b).Shape()


def fuse(a, b):
    return BRepAlgoAPI_Fuse(a, b).Shape()


# inside of the rim (the PCB only fills part of it), plus room in the rim for the board's
# bottom-right screw lobe (board thickness only: the boss above clamps it)
cam = (CAMERA[0] - 1, CAMERA[1] - 1, CAMERA[2] + 1, CAMERA[3] + 1)
x0, y0, x1, y1 = EDGE_KEEP, EDGE_KEEP, PHONE_W - EDGE_KEEP, PHONE_H - EDGE_KEEP
d = CLR
cavity = [(x0 - d, y0 - d), (x1 + d, y0 - d), (x1 + d, y1 + d), (x0 - d, y1 + d)]

shell = box(0, 0, PHONE_W, PHONE_H, BOT, TOP)
shell = cut(shell, prism(cavity, BOT, CEIL))                                  # board space + air above the phone
shell = cut(shell, cyl(SCREWS[3][0], SCREWS[3][1], TAB_R + CLR, BOT, 0.0))    # the board's screw lobe
shell = fuse(shell, box(cam[0] - 1.0, cam[1] - 1.0, cam[2] + 1.0, cam[3] + 1.0, BOT, TOP))   # wall round the camera
# sensor: tube around the board's sensor hole
sx, sy, sr = SENSOR
shell = fuse(shell, cyl(sx, sy, sr + 0.5 + 1.0, BOT, CEIL))                  # (no board there: down to the phone)
shell = cut(shell, cyl(sx, sy, sr + 0.5, BOT - 1, TOP + 1))

# screw bosses: clamp the board where it's under the screw, else reach the phone back
for (x, y), on_board in zip(SCREWS, ON_BOARD):
    shell = fuse(shell, cyl(x, y, BOSS_D / 2, 0.0 if on_board else BOT, CEIL))
    shell = cut(shell, cyl(x, y, SCREW_HOLE / 2, BOT - 1, TOP + 1))
    shell = cut(shell, cyl(x, y, SCREW_HEAD / 2, TOP - HEAD_DEPTH, TOP + 1))

shell = cut(shell, box(*cam, BOT - 1, TOP + 1))                               # camera window (after the bosses: keep it clear)

if HOLD_DOWN:  # pads from the plate down onto the bare board, and posts onto the pogo
    for (px, py) in PADS:                                           # tongue (the pogo pins push there)
        shell = fuse(shell, box(px - PAD_HW[0], py - PAD_HW[1], px + PAD_HW[0], py + PAD_HW[1], 0.0, CEIL + 0.01))
    shell = fuse(shell, box(*RIB, 0.0, CEIL + 0.01))
    for (x, y) in POSTS:
        shell = fuse(shell, box(x - 1.0, y - 1.0, x + 1.0, y + 1.0, 0.0, CEIL + 0.01))

for (ax, ay), (bx, by) in HEADERS:                                  # windows for the female headers
    h = 1.27 + HDR_CLR
    shell = cut(shell, box(min(ax, bx) - h, min(ay, by) - h, max(ax, bx) + h, max(ay, by) + h, 0.0, TOP + 1))

sx_, sy_, shx, shy = SWD_JST                                       # window over the JST SWD socket: the plug goes in from above
shell = cut(shell, box(sx_ - shx, sy_ - shy, sx_ + shx, sy_ + shy, 0.0, TOP + 1))

for (x, y, r) in BUTTONS + LIGHTS + BOOTSEL:                                  # windows for the button and the LED
    shell = cut(shell, cyl(x, y, r, 0.0, TOP + 1))

# slot through the right wall at the Pico's USB receptacle (which overhangs the board's right edge):
# a micro-USB plug goes in with the TOH on the phone. Full wall height and the plate's edge above it,
# so the plug's overmould fits.
sw = USB_SLOT
shell = cut(shell, box(x1 - 0.4, PICO_Y - sw / 2, PHONE_W + 1, PICO_Y + sw / 2, BOT - 1, TOP + 1))

# slot through the left wall at the Qwiic connector (J3, side entry, its mouth at the board's west edge): a Qwiic cable
# plugs in with the cover on. Clear of the phone's side buttons (y 33-80).
shell = cut(shell, box(-1, QWIIC_Y - QWIIC_SLOT / 2, x0 + 0.4, QWIIC_Y + QWIIC_SLOT / 2, BOT - 1, TOP + 1))

# plungers for the flat switches: a stem through the window, a collar under the plate. Each sits on its switch and
# is held in by the plate; put them in before fitting the cover. Printed separately (plungers.stl, collar down).
def plunger(x, y, z0):
    return fuse(cyl(x, y, COLLAR_R, z0, z0 + COLLAR_H), cyl(x, y, PLUNGER_R, z0, TOP + PLUNGER_OUT - SW_H + z0))
assert SW_H + COLLAR_H < CEIL - 0.3, "the collar clears the plate's underside"
plungers_in_place = [plunger(x, y, SW_H) for (x, y, r) in BUTTONS]
plungers_flat = [plunger(8.0 * i, 0.0, 0.0) for i in range(len(BUTTONS))]

from OCP.TopoDS import TopoDS_Compound
from OCP.BRep import BRep_Builder
def compound(shapes):
    c = TopoDS_Compound(); bb = BRep_Builder(); bb.MakeCompound(c)
    for s_ in shapes:
        bb.Add(c, s_)
    return c

here = os.path.dirname(os.path.abspath(__file__))
w = STEPControl_Writer(); w.Transfer(compound([shell] + plungers_in_place), STEPControl_AsIs); w.Write(os.path.join(here, "cover.step"))
BRepMesh_IncrementalMesh(shell, 0.05, False, 0.3, True)
s = StlAPI_Writer(); s.Write(shell, os.path.join(here, "cover.stl"))
pf = compound(plungers_flat)
BRepMesh_IncrementalMesh(pf, 0.02, False, 0.2, True)
s.Write(pf, os.path.join(here, "plungers.stl"))
print(f"cover: {PHONE_W} x {PHONE_H} mm, {TOP + T_PCB:.1f} mm above the phone back; plungers {TOP + PLUNGER_OUT - SW_H:.1f} mm long; "
      "wrote cover.step, cover.stl, plungers.stl")
