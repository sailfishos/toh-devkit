# An optional cover

The kit comes without a cover. This folder holds a 3D-printable cover design for the devkit board on the Jolla Phone (2026). It's a starting point to print and adapt when you build your own hardware for The Other Half (TOH). Its positions follow the board's layout, and it's updated with the board.

`cover.py` builds the cover around the board and writes three files:
- `cover.stl`, for printing. Print it upside down, with the top plate on the bed.
- `cover.step`, for KiCad's 3D view (footprint `COVER1`, hidden by default). `board/generator/build.sh outputs` renders it as `cover_solid.png` and `cover_xray.png` in each variant's `board/output/<variant>/renders/`.
- `plungers.stl`, the two button plungers, for printing collar down. Drop one into each button window from below before fitting the cover.

It needs `pip install cadquery-ocp`. Run it with `python3 cover.py`. Its board positions are **copies** of those in `../generator/gen_pcb.py`, so keep them in step when the board changes.

What it has:
- **Shell:** a 2.7 mm wall in the 3 mm rim, and a 1.0 mm top plate 0.3 mm above the USB receptacle of the Raspberry Pi Pico 2. The cover stands 6.7 mm above the phone's back (on the 1.6 mm board).
- **Screws:** four M1.4 bosses with counterbores, at the phone's four inserts. The bottom two clamp the board. The phone's inserts are 2 mm deep, so a screw can be at most 2 mm longer than what it passes through:
  - through the cover's bosses, that's M1.4 × 7 mm (not in the kit): the counterbore floor is 5.1 mm above the phone's back, so a 7 mm screw puts 1.9 mm of thread into the 2 mm insert.
  - without the cover, through the 1.6 mm board alone, that's at most 3.6 mm: the kit's 3 mm screws put 1.4 mm of thread into the insert.
- **Hold-down:** a 1 mm rib onto the board's top edge, a 4 × 6 mm pad south-west of J3, and two posts on the pogo tongue just above the pogo pads. Together they press the board onto the phone's pogo pins.
- **Windows in the top plate:**
  - one around each socket: J2, J5 and J6 north of the Pico, and J7 south of it. The 5 mm sockets end flush with the plate's top, so jumper wires plug in with the cover on.
  - one over J1, the SWD connector
  - a 3.4 mm round window over each switch (SW1, SW2). The switches are flat (1.5 mm), so a printed plunger in each window reaches down to it: a 2.9 mm stem standing 1 mm above the plate, with a 4.8 mm collar under the plate that keeps it in.
  - a 2 mm window over the LED (D2)
  - a 3.2 mm hole over the Pico's BOOTSEL button. The button sits under the plate: press it with a pen tip.
  - the phone's camera window and sensor hole.
- **Slots in the walls:** 12 mm wide in the east wall for the Pico's USB plug, and 7 mm wide in the west wall for a Qwiic cable on J3.

When you adapt it, check these on a print:
- The BOOTSEL hole is over the real Pico 2's button, and a pen tip reaches it.
- The sockets, the SWD and Qwiic plugs, the plungers and the micro-USB plug's overmould all fit through their windows and slots, and the plungers move freely.
- The cover seats with the board under it.
