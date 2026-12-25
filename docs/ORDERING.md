# Ordering the board at JLCPCB

You don't need this to use the kit. It's for when you've changed the devkit board for the Jolla Phone (2026) and want your own made. It walks through jlcpcb.com's order form for a prototype run of about 5 assembled boards. JLC's form changes from time to time, so treat the settings as a guide.

For background, see [HARDWARE.md](HARDWARE.md). For the bring-up checks, see [OPEN_ISSUES.md](OPEN_ISSUES.md).

## 1. Files to upload

JLC needs three files: the gerbers (the board's layers), the BOM (the parts list) and the CPL (where each part goes). `board/generator/build.sh` writes one folder of them per kit variant. The gerbers are the same in both.

- **Without the Pico:** `board/output/without-pico2/`. You solder a Raspberry Pi Pico 2 on afterwards, or leave it off.
- **With the Pico:** `board/output/with-pico2/`. JLC places and reflows the Pico 2 too (U1, LCSC C41407547, an extended part). This one needs Standard assembly, with edge rails and an X-ray check (section 3).

| JLC field | File |
|---|---|
| PCB order: "Add gerber file" | `toh_pico2_dev2_gerbers.zip` |
| PCB Assembly: "Add BOM file" | `toh_pico2_dev2_bom_jlc.csv` |
| PCB Assembly: "Add CPL file" (pick and place) | `toh_pico2_dev2_cpl_jlc.csv` |

Each variant is a separate order, with its own BOM and CPL. Upload the files from your latest build. Don't upload `toh_pico2_dev2_bom.csv` or `toh_pico2_dev2_pos.csv`: they're KiCad's own formats, not JLC's.

## 2. PCB settings

JLC reads the size from the gerbers: about 70 × 70 mm, including the pogo tongue and the screw lobe. The board has 2 layers.

| Field | Setting | Why |
|---|---|---|
| Product | Standard PCB/PCBA | |
| Base material, layers | FR-4, 2 | |
| PCB Qty | 5 | the cheapest step |
| Delivery format | Single PCB | the tongue and lobe make panels awkward; the board has its own two tooling holes (TH1, TH2) |
| **PCB thickness** | **1.6 mm** | the production board's thickness: the screw lengths and the optional cover assume it |
| PCB colour, silkscreen | green, white | any colour works |
| **Surface finish** | **ENIG** (1U" gold) | flat pads for the Pico's castellations and the fine-pitch parts, and gold on the pogo pads that touch the phone's pins |
| Outer copper weight | 1 oz | |
| Via covering | Tented | |
| Min via hole size / diameter | 0.3 mm / (0.4 / 0.45 mm) | every via is 0.3 / 0.6 mm |
| Board outline tolerance | ±0.2 mm (regular) | |
| **Confirm production file** | **Yes** | you see JLC's processed files before production |
| Mark on PCB | Remove mark | otherwise JLC prints its order number wherever it likes |
| Electrical test | Flying probe, full test | |
| Gold fingers, castellated holes, edge plating | No | the castellations are on the Pico, not on this board |

Leave the advanced options at their defaults.

After the upload, look through JLC's gerber viewer. Check:
- the outline (tongue, lobe)
- the non-plated holes: the two 1.6 mm screw holes MH1 / MH2, the two tooling holes (TH1 in the screw lobe, TH2 top left) and the Pico's four 2.2 mm alignment holes
- the fiducials
- the silkscreen.

JLC's free **JLCDFM** tool gives a more detailed check of the same zip.

## 3. Assembly settings

| Field | Setting | Why |
|---|---|---|
| PCB Assembly | on, top side | every part is on the top |
| **PCBA type** | **Economic** without the Pico, **Standard** with it | Economic has the lower set-up fee and needs no edge rails. JLC places the Pico 2 only in Standard assembly, and checks its soldering by X-ray |
| PCBA qty | 5 | |
| **Tooling holes** | **Added by customer** | TH1 and TH2 are on the board, so JLC doesn't drill its own |
| **Edge rails** (Standard only) | JLC adds them; it won't assemble this board in Standard without | ask for the break-off tabs on the main board's top and left edges. Keep them off the pogo tongue, whose bottom edge and pads must stay clean, and off the screw lobe, which stands 2 mm out past the right edge |
| **Confirm parts placement** | **Yes**, and tick "Do not confirm automatically" | the order waits for your check of the placement (section 5) |
| Parts selection | By customer | the BOM has the exact LCSC part numbers |
| Conformal coating | **No** | it would cover the Pico's pads and the pogo pads |

Leave the other assembly options at their defaults, with lead-free solder paste. In the with-Pico order, take the X-ray inspection JLC offers for the Pico 2's castellations.

## 4. Parts page

- On each BOM line, the part JLC matched should be exactly the LCSC part number in the BOM. If JLC shows the part-number column empty, map the "JLCPCB Part #" column in the column-mapping dialog.
- Several parts are JLC "extended" parts. Each one adds a one-off loading fee per order. They are U5, U7, L1, D3–D6, the two socket types (1×3 and 1×10), J1, J3, and in the with-Pico variant the Pico 2. The switches SW1 / SW2 are basic parts.
- JLC doesn't place the solder jumpers (JP1–JP5), the test pads (TP1–TP4), the pogo pads, J4's pads or R30, which is left unfitted. They're copper only, so the BOM and CPL leave them out.
- Check stock before ordering, especially the 1×10 sockets (two per board) and the Pico 2.
- Without the Pico, the stencil still puts paste on its pads, so they come out tinned.

## 5. Placement preview

Check each of these in JLC's placement preview. Several rotations haven't been checked against JLC's models yet ([OPEN_ISSUES.md](OPEN_ISSUES.md)).

| Part | What to check |
|---|---|
| U5, U7 (SOT-23-5) | pin 1 matches |
| U6 (SOT-23) | pin 1 matches |
| U8 SN74LVC1G126 (SOT-23-5) | pin 1 (OE) matches the footprint's mark |
| D1 SS34 | the cathode bar faces east, towards the board edge and Pico pin 39. Reversed, the phone can't power the Pico |
| D2 (LED) | the cathode matches the footprint's mark |
| SW1, SW2 | square on their four pads |
| D3–D6 ESD5Z5.0 | the cathode band faces south, towards the pogo pads. Reversed, a diode clamps its line to GND |
| J1 (SWD) | its pads face west, away from the Pico; pin 1 (SWCLK) north |
| J3 (Qwiic) | its mouth faces the board's west edge |
| J2, J5, J6, J7 (sockets) | pin 1's foot on pad 1's side |
| U1, the Pico 2 (with-Pico variant) | USB end at the board's right edge, square pin-1 pad top right |
| Resistors, capacitors (C10 / C11 next to the switches), L1 | centred on their pads |

## 6. Quote and order

Stop at the cart to get a quote. It covers the board, assembly, extended-part fees and shipping. After payment, JLC's engineers review the files. They email you with any questions before they build.
