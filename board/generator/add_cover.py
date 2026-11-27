"""Add (or refresh) the board-only COVER1 footprint that carries the 3D-printable cover model
(../mech/cover.step) at TOH (0, 0). It has no pads, so routing, DRC, BOM and placement files are
unaffected. Run with KiCad's bundled python: add_cover.py BOARD.kicad_pcb"""
import os, sys
import pcbnew

P = sys.argv[1]
b = pcbnew.LoadBoard(P)
old = b.FindFootprintByReference("COVER1")
if old:
    b.Delete(old)
lib = os.path.join(os.path.dirname(os.path.abspath(P)), "lib", "toh_pico2_dev2.pretty")
fp = pcbnew.FootprintLoad(lib, "TOH_Cover")
fp.SetFPID(pcbnew.LIB_ID("toh_pico2_dev2", "TOH_Cover"))
fp.SetReference("COVER1")
b.Add(fp)
fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(100.0), pcbnew.FromMM(100.0)))   # TOH (0, 0) = board (OX, OY)
pcbnew.SaveBoard(P, b)
print("cover footprint added")
