# The board in detail

This page covers the devkit board for The Other Half (TOH), the back-cover connector of the Jolla Phone (2026): what's on it, where it sits and why. For the pin-by-pin facts in machine-readable form, see [`board/board.json`](../board/board.json). For what can harm the phone, see [WARNINGS.md](WARNINGS.md).

All coordinates are TOH coordinates in mm. The origin is the top-left corner of the phone's back, seen from the back. x runs right and y runs down.

## At a glance

- **Size:** a main board with the Raspberry Pi Pico 2, plus a 15 mm pogo tongue and a small lobe round the bottom-right screw. The pogo tongue is the narrow strip that reaches down to the phone's pogo pins. Overall the board is about 70 × 70 mm (`board/board.json`, `board.outline_mm`). It has 2 layers on 1.6 mm FR-4, with an ENIG finish.
- **Fixing:** two M1.4 screws through MH1 (bottom-left corner) and MH2 (the lobe) into the phone's two bottom screw inserts. The board is 1.6 mm thick and the inserts are 2 mm deep, so use screws at most 3.6 mm long. Each screw hole has a silkscreen ring round it on the top.
- **Bottom layer:** the main board faces the phone, and its bottom layer carries nothing but GND. The phone's battery plate touches the board's back there, so a scratch through the solder mask must not short a track to it. Only the pogo tongue has other copper on the bottom layer: the pogo pads, and a short run from each up to a via.
- **Directions:** everything is seen from the back of the phone, as in the render below.
  - North is the board's top edge, where the row of sockets is.
  - South is the bottom, where the pogo tongue is.
  - East is the right edge, at the Pico's USB end.
  - West is the left edge, at the Qwiic connector.
- **Revision:** the back of the board says "Model: JP2026-TOH-DEVKIT REV 2". REV 2 is revision PICO-DEV2-2 in the schematic and in `board/board.json`. Quote either one when you report a problem. The first test boards were REV 1; "What changed in REV 2" below lists the differences.
- **Generated:** the KiCad project, `board/board.json` and every file in `board/output/` come from `board/generator/` (see "Changing the board").

## What changed in REV 2

The first test boards were REV 1. REV 2, the production board, changes:
- **INT:** driven by a buffer (U8) with GP19 high to raise it, instead of a transistor with GP19 low. INT now stays low at power-up ("INT, in one paragraph"). The firmware needs the REV 2 build.
- **Buttons:** flat 1.5 mm switches instead of 7 mm ones, with a 100 nF capacitor across each.
- **Sockets:** 5 mm tall instead of 8.5 mm, on one grid with J2, so one long male header fits all three.
- **Jumpers:** JP3 takes the TOH memory off the phone's bus, and JP4 / JP5 take the Qwiic port off it. JP1 / JP2 are as before.
- **ID resistor:** R20 has room round it to lift it, with an unfitted 0805 footprint (R30) beside it for a value of your own.
- **Soldering room:** more room for the iron round the Pico, and rounded, shorter pads on its north row.
- **5 V sense:** R23 / R24 are 4.7 kΩ, against RP2350 erratum E9.
- **Markings:** the model, the jumpers' uses, the documentation link and an ESD symbol on the back; rings round the screw holes; two tooling holes instead of three (the third looked like a screw hole).
- **Board:** 1.6 mm thick with an ENIG finish.

## Pinout

![The board, top side](../board/output/with-pico2/renders/front.png)

These are the sockets, pin 1 first. The pin numbers are the ones in `board/board.json`.
- **J5** (north, east half; pin 1 at the east end): GP0, GP1, GND, GP2, GP3, GP4, GP5, GND, GP6, GP7.
- **J6** (north, west half; pin 1 at the east end): GP8, GP9, GND, GP10, GP11, GP12, GP13, GND, GP14, GP15.
- **J2** (north, far west): 3V3, GND, VSYS.
- **J7** (south of the Pico; pin 1 at the east end): GND, GP27 (ADC1), GP26 (ADC0).
- **J3**, Qwiic (west edge): GND, 3V3, SDA, SCL. This is the phone's bus.
- **J1**, SWD (west of the Pico): SWCLK, GND, SWDIO.

Each pin's position in mm is in `board/board.json` (`headers`).

The silkscreen names what each part is wired to, not its reference:
- **GP16** is the button SW1.
- **GP18** is the LED D2.
- **RESET** is the reset button SW2.
- **SWD** is J1, and J3 has SparkFun's Qwiic logo.
- **ID** brackets R20 and R30, the ID resistor and its spare footprint.

Pin labels run along both rows of the Pico's pads. Every vertical label reads top to bottom, like the Pico 2's own. Leader lines join each north label to its Pico pin, and the Pico's pins 31–33 to J7's three pins.

The screw holes are the two 1.6 mm holes, and they aren't labelled. MH1 is in the bottom-left corner. MH2 is in the round lobe at the bottom right, next to the pogo tongue. The two smaller 1.15 mm holes, one in the lobe and one at the top left, are JLC's tooling holes. No screw goes there. `board/board.json` lists every hole (`board.holes`).

**SPI and UART on the north sockets.** The RP2350 has fixed pin functions:
- SPI0: RX GP4, CSn GP5, SCK GP6, TX GP7 (or GP0–GP3).
- SPI1: RX GP8 / GP12, CSn GP9 / GP13, SCK GP10 / GP14, TX GP11 / GP15.
- UART0: TX GP0, RX GP1 (or TX GP12, RX GP13). UART1: TX GP4, RX GP5 (or TX GP8, RX GP9).
- I²C1 (as a controller, with your own pull-ups): see "The Pico's own I²C" below.

For example, a LoRa radio module goes on SPI1 (GP10–GP13), plus a GPIO or two for its reset and interrupt.

## Prototyping: what to get and how to wire it

The board's sockets (J2, J5, J6, J7) are 2.54 mm female headers. Anything with a male 2.54 mm pin plugs straight in. For a first prototype, get:

- **A breadboard.** Half-size is enough. Put it beside the board on the phone, or on your desk with the board on USB.
- **Male-to-male jumper wires** (Dupont, 10–20 cm), from the board's sockets to the breadboard. Use male-to-female ones if your parts have pins.
- **2.54 mm male pin headers.** They make a short plug for a socket, or you solder them onto a breakout board.
- **Breakout boards at 3.3 V:** sensors, displays, radios. Check the logic level: the Pico and the phone's bus are 3.3 V.
- **For J3 (Qwiic):** a Qwiic / STEMMA QT cable, or a Qwiic-to-jumper cable. Remember that J3 is the phone's bus.
- **4.7 kΩ resistors**, as pull-ups for a sensor on the Pico's own I²C (I²C1) whose board has none. Never put them on the phone's bus.
- **LEDs with 330 Ω–1 kΩ series resistors, and tactile buttons.** These are the usual first additions. Wire a button from a GPIO to GND and use the Pico's internal pull-up. A GPIO drives a few mA comfortably. The board's own LED runs at about 1.3 mA through 1 kΩ.
- **A multimeter**, to check 3V3 and VSYS before you plug in a part.

How to wire it:
- **Power:** J2 gives 3V3 and VSYS, with GND between them. 3V3 comes from the board's regulator and supplies up to about 1 A. VSYS is about 4.7 V. The phone supplies 1 A at 5 V, and the Pico, J2 and everything you add share it.
- **Labels:** the board prints each socket pin's name next to it (`GP0`…`GP15`, `3V3 GND VSYS`, `GP26 GP27 GND`), not the J numbers used in these docs. The `SDA` / `SCL` / `INT` printed south of the Pico mark the phone's lines.
- **Signals:** the Pico's GP0–GP15 are on J5 / J6 ("Pinout" above shows which GPIO is on which pin). GP26 / GP27 on J7 are for analogue inputs. "Pinout" also lists the pin choices for I²C1, SPI and UART.
- **Wires and the pogo pads:** keep wires clear of the pogo pads. J4's two pads on the tongue are the exception: solder its wires flat and lead them away from the pads. Also make sure wires in the north sockets don't lever the board off the phone's pogo pins.

Before you plug anything in, read the short version in [WARNINGS.md](WARNINGS.md). In brief: what you wire must not push power into the phone when it's off.

## The phone interface

The board meets the phone at the JP2601 pogo pads (J10) on its tongue. JP2601 is the phone's specification for this connector.

- **5 V in:** pogo pin 7 powers the board with 5 V, at most 1 A (JP2601). The board's 5 V, GND and charging paths are sized with margin, for 2 A.
- **Charging input on J4:** pogo pin 1 is the phone's charging input, so power flows *into* the phone on it.
  - It's brought out to J4 on the tongue: two 2.2 × 1.8 mm pads (GND, CHG) for battery-extender or Qi experiments.
  - Pin 1 takes 5–9 V, at most 1 A, into the phone (JP2601). The board's path to it is sized for 2 A.
  - The phone takes power on pin 1 only while no USB charger is connected. With a USB charger in, it turns charging from the TOH off.
  - A cover that charges the phone also says so in its TOH memory, with the descriptor's `PI` flag (`POWER_INPUT` in `software/host/toh-client/src/lib.rs`, or `toh-template-ctl eeprom-image FILE power-input`). The template leaves it off.
  - A cover that only charges the phone, such as a Qi receiver or a battery pack, needs no Pico and no service. It needs J4, and a descriptor with `PI` set in its TOH memory, written with `toh_writer` from the phone ([WITHOUT_PICO.md](WITHOUT_PICO.md), "4. A charging-only cover").
  - Still to be seen on the board, as part of the bring-up checks ([OPEN_ISSUES.md](OPEN_ISSUES.md)): whether the phone needs `PI` before it takes power from pin 1, how much current it actually takes (JP2601 allows up to 1 A), and whether Symbiosis wants a TOH config for such a cover.
- **I²C:** 3.3 V, and the phone is the only controller. Its controller is I3C-capable and runs the bus in mixed mode. I²C devices such as the Pico see it as I²C at 400 kHz. The phone has the pull-ups. There are **none on the board**, and you must not add any.
- **ID resistor:** R20, 10 kΩ 1 %. It tells the phone that the TOH memory is 8-bit addressed with 256-byte blocks.
- **TOH memory:** U5, a 24C16 EEPROM (FT24C16A) at **0x50–0x57**. It has its own 3.3 V regulator, U6, which runs from the phone's 5 V.
  - At attach, the phone reads the cover's JTOH descriptor from it, whether or not the Pico runs.
  - WP is tied to GND, so it stays writable.
  - It comes blank. You write the cover's descriptor into it once, on the phone, with Symbiosis's `toh_writer` ([BY_HAND.md](BY_HAND.md), "First attach").
  - The template firmware never touches it.
- **INT:** see the next section.
- **ESD:** each pogo line on the tongue has one ESD5Z5.0 TVS diode (D3 INT, D4 SDA, D5 SCL, D6 +5V). Each adds about 80 pF on the I²C lines. The bus allows 400 pF.

## INT, in one paragraph

INT is the phone's interrupt line. The JP2601 spec keeps it **low by default**, and the phone uses that to detect a TOH. A TOH may raise it to at most 1.8 V, and only with the phone's permission.

On this board, **INT goes high while the Pico drives GP19 high**. R22 (2.7 kΩ to GND) holds INT low. U8, an SN74LVC1G126 buffer, drives it to 1.65 V through R21 (2.7 kΩ), but only while GP19, which is both its input and its enable, is high. U8 runs on U6's 3.3 V, which only exists while the phone supplies 5 V. R26 (4.7 kΩ) holds GP19 low, so INT stays low before the Pico runs, while the phone's 5 V comes up, with an unflashed Pico and with no Pico at all.

So:
- drive GP19 high to raise INT, and only once the phone has allowed it;
- drive it low, or make it an input, to release it.

The first test boards (REV 1) drove INT the other way round, through a transistor, with GP19 low to raise it. Their INT also rose briefly at every power-up. Build the firmware for the board you have (`software/README.md`, "INT").

The template raises INT only after the phone has given permission (command `06`), and only as a short pulse (1 ms), once per event: the phone's INT is edge-triggered, and a held-high INT looks to the phone like the TOH being removed.

Symbiosis (0.4.1, November 2026) passes INT to a service that subscribes to it (`SubscribeInterrupts`, with `access: interrupts:` in the TOH config). The template's service doesn't use that yet. It polls instead ([OPEN_ISSUES.md](OPEN_ISSUES.md)).

## The Pico 2

U1 is a Raspberry Pi Pico 2. It's soldered flat by its castellated edge across the middle of the board. Its USB end is at the right edge, right above the pogo tongue.

Which Pico to use:
- The template firmware is for the Pico 2 (RP2350).
- A Pico 1 (RP2040) fits the footprint, but the firmware won't run on it without porting.
- A Pico 2 W fits too, but it uses GP23, GP24, GP25 and GP29 for its radio. The template drives GP25 as an LED, so take that out of the firmware first.

How it's wired:
- **Power:** the phone's 5 V goes into VSYS (pin 39) through D1, an SS34 Schottky diode (3 A). On USB, the Pico's own VBUS-to-VSYS diode takes over, and D1 keeps USB's 5 V off the phone's pin.
- **The phone's bus:** I²C0 on GP20 / GP21 (pins 26 / 27). The template's I²C target is at 0x58.
- **INT:** GP19 (pin 25), through U8 (above).
- **Phone 5 V sense:** GP28 (pin 34, ADC2) through R23 / R24 (4.7k / 4.7k). It reads about 2.5 V while the phone supplies 5 V, and 0 V when only USB powers the Pico. The resistors are 4.7 kΩ, not more, because of RP2350 erratum E9: an input held low through more than about 8.2 kΩ can latch high.
- **Unconnected:** the Pico's 3V3(OUT) (pin 36). J2's 3V3 comes from the board's own regulator. Never tie the two together.

## Buttons and LED

These sit south of the Pico, right below the pins they use:

- **SW1**, the board's button, on **GP16** (pin 21) to GND. Use the internal pull-up. Pressed reads low.
- **D2**, a red LED with R25 1k, on **GP18** (pin 24). High is on, at about 1.3 mA. The template lights it together with the Pico's own LED (GP25).
- **SW2, reset:** the Pico's RUN (pin 30) to GND.
- **BOOTSEL** is the Pico's own button, on the module.

Both switches are flat 5.1 × 5.1 mm SMD tactile switches, 1.5 mm tall, low enough to stay out of the soldering iron's way. A 100 nF capacitor across each (C11 on SW1, C10 on SW2) keeps noise off RUN and GP16, which hang on the RP2350's weak internal pull-ups. On GP16 it also debounces in hardware (about 5 ms); keep the firmware's debouncing anyway.

## Headers and connectors

All headers and connectors are SMD and placed by JLC. Nothing goes through the board. The 2.54 mm sockets are 5 mm tall female headers (HX PM2.54-1xNP TP-YQ).

- **J5 / J6, the Pico's north pins:** two 1×10 sockets in a row, carrying the Pico's pins 1–10 (J5) and 11–20 (J6). Together that's GP0–GP15 and four GND.
  - J2, J6 and J5 share one 2.54 mm grid, with one empty position between J2 and J6 and one between J6 and J5. So one continuous 25-pin male header, with positions 4 and 15 pulled, plugs into all three at once.
  - Each socket numbers its own pins 1–10 ("Pinout" above).
  - J5 sits right over the Pico's pins 1–10, and each pin is a straight track down into its Pico pad. J6 sits one pitch west of the Pico's pins 11–20, so its tracks take a 45° jog of one pitch just below the labels.
  - The tracks stay outside the Pico's 3 mm soldering zone. So you can solder a Pico on after assembly, with the sockets in place.
- **J2, power (1×3):** 3V3, GND, VSYS. GND is in the middle, so a plug one pin off can't join 3V3 to VSYS.
  - **3V3** comes from the board's own buck regulator, U7 (TLV62569), which runs from VSYS. It supplies up to about 1 A, also without a Pico, and never feeds back into the phone (D1). Everything on the board shares the phone's 5 V. Today that's 1 A (about 5 W): enough for 1 A at 3.3 V from J2 plus the Pico, with about 0.2 A left on VSYS.
  - **VSYS** is the phone's 5 V after D1 (about 4.7 V), or USB's 5 V.
- **J7, analogue inputs (1×3, south of the Pico):** GP26 (ADC0), GP27 (ADC1) and GND, from west to east. The socket's own pin 1 is GND, at the east end.
- **JP1 / JP2, solder jumpers next to J7:** they're open as delivered (the back of the board says which is which). When closed, they put the phone's SDA (JP1, on GP26) and SCL (JP2, on GP27) on J7. That's for a microcontroller of your own on J7, or for putting the Pico's second I²C block on the phone's bus. Once they're closed, GP26 / GP27 follow the I²C rules in [WARNINGS.md](WARNINGS.md).
- **J3, Qwiic:** a 4-pin JST SH connector, side entry at the board's west edge. It carries the phone's I²C bus for Qwiic / STEMMA QT boards, with or without the Pico. Pins: 1 GND, 2 3V3 (U7), 3 SDA, 4 SCL. The phone is the only controller, so a Qwiic board is a target that the phone talks to. Most Qwiic boards have their own pull-ups: see [WARNINGS.md](WARNINGS.md).
  Before you plug a Qwiic board into J3, check that:
  - its address is off 0x50–0x58 and is listed under `devices:` in the TOH config;
  - you know its pull-ups are only safe while the phone supplies 5 V ([WARNINGS.md](WARNINGS.md));
  - it tolerates the phone's I3C mixed-mode traffic, which means a 50 ns spike filter on its inputs (usual, but worth checking);
  - you know whether it needs a configuration write before it measures. Many sensors do (the VEML7700, for one), so read from it only once it's set up.

  A part that the Pico should read goes on J5 / J6 instead (I²C1), with a Qwiic-to-jumper cable.

  J3's SDA / SCL reach the phone's bus through two solder jumpers east of it, JP5 (SDA) and JP4 (SCL). They come bridged. Cut both to take J3 off the phone's bus, then wire the test pads on J3's side of them (labelled SDA and SCL) to a Pico I²C1 pair: the Pico then runs the Qwiic port as its controller. That's the way for devices that need clock stretching, which the phone's controller can't do, or for a breakout whose pull-ups must stay off the phone's bus. The Pico must then provide the pull-ups if the breakout has none. A blob of solder across each jumper puts J3 back on the phone's bus. Two more pads above J3, 3V3 and GND, let you wire an I²C board of your own without a Qwiic cable.
- **J1, SWD:** Raspberry Pi's 3-pin JST debug connector, as on a Pico H (1 SWCLK, 2 GND, 3 SWDIO). A Raspberry Pi Debug Probe's JST cable plugs straight in.
- **J4, charging input:** two wire pads on the tongue (above).
- **USB:** the Pico's own micro-USB receptacle overhangs the board's right edge, so you can plug in a cable with the board on the phone.

Two GPIOs are free but on no header: GP17 (pin 22) and GP22 (pin 29). They're on the Pico's own south pads.

There is no prototyping area. Circuits go on wires off the headers and labelled pads, or on a small second board.

## The Pico's own I²C

The phone reaches the Pico on I²C0 only (GP20 / GP21). That leaves I²C1 free for the Pico to talk to chips of its own, as a controller. It works on any of these north-row pin pairs: GP2 / GP3, GP6 / GP7, GP10 / GP11 or GP14 / GP15. That bus needs its own pull-ups (2.2–4.7 kΩ to 3V3).

As delivered, the Pico can't drive Qwiic boards on J3: J3 is on the phone's bus, and there the phone is the controller. Cut JP4 / JP5 to give J3 to the Pico ("Headers and connectors" above).

The RP2350 has only two I²C blocks. If you close JP1 / JP2 to put I²C1 on the phone's bus (GP26 / GP27), I²C1 is a target there. It then can't also be a controller on the north pins.

## Your own microcontroller instead of the Pico

Leave the Pico off and wire your microcontroller to the pads of the Pico footprint. They're labelled on the board:

- **pad 25, INT:** U8's input and enable (R26 holds it low). Drive it high to raise INT, but only once the phone has allowed it, and low otherwise. INT's own level comes from U8 on the phone's 5 V, so nothing on this side can push the phone's INT pin past 1.8 V.
- **pads 26 SDA / 27 SCL:** the phone's I²C, at 3.3 V with the phone's pull-ups. Add none. Or close JP1 / JP2 and use J7.
- **pad 23, GND**, and power from J2: **VSYS** or **3V3**.

U5 answers at 0x50–0x57, so your microcontroller doesn't have to. It must use a target address of its own, off 0x50–0x57.

To answer at 0x50 yourself instead, cut JP3, the solder jumper in U5's SDA, west of U5 on the tongue. That takes U5 off the phone's bus. Treat it as cut-only: it sits 0.35 mm from U5's pins, so put it back with a short wire across its pads, not a blob of solder.

Its descriptor goes into U5 the same way as the template's: with Symbiosis's `toh_writer` on the phone ([BY_HAND.md](BY_HAND.md), "First attach"). To build the image, either set your IDs and names in `software/host/toh-client/src/lib.rs` and run `toh-template-ctl eeprom-image`, or use Symbiosis's `create_toh_bin` with a YAML description ([WITHOUT_PICO.md](WITHOUT_PICO.md), "5. Write the TOH memory").

Don't use an EEPROM programmer on the board. U5 gets power only from the phone's 5 V, through U6, and a programmer's own supply could feed U6's output backwards.

## Soldering the Pico (kit without a Pico)

The footprint is laid out for someone who's clumsy with a soldering iron:

- **Long pads:** every castellation pad reaches 2.0 mm past the module's edge.
- **A 3 mm soldering zone** beyond the pads' outer ends, on both long sides. It has no parts and no vias, only the GND pour and tracks. The one exception is the 5 V sense divider R23 / R24, 0.8 mm south of pins 37 / 38. Mind it when you solder pin 38. The generator checks this room for every part, and the sockets and switches keep well clear of it.
- **Thermal reliefs** on the GND pads, so they heat up like the others.
- **Alignment holes:** four 2.2 mm holes under the Pico's own 2.1 mm mounting holes.
- **Rounded pads:** all pads are rounded alike, pin 1 too; the "GP0" label beside it marks pin 1.
- **Silkscreen** under the module (its west-end line and "PICO 2"), to line it up.
- **Pre-tinned pads:** JLC's stencil puts paste on them even without the module, so they arrive tinned.

The steps, from pinning the module with two M2 screws through opposite alignment holes to taking them out again, are in [WITHOUT_PICO.md](WITHOUT_PICO.md), "1. Solder on a Pico 2". The module must sit flat, with no header or wire under it.

## Assembly and ordering

JLC assembles every part on the top side. There are two kit variants:
- `board/output/with-pico2/`: JLC also places the Pico 2.
- `board/output/without-pico2/`: you solder the Pico yourself.

If you change the board and order your own, [ORDERING.md](ORDERING.md) walks through JLC's order form.

`board/output/` is a snapshot: the files the REV 2 production batch was ordered from (gerbers, drill files, JLC's BOM and CPL), kept exactly as sent to JLC. Regenerating it (`board/generator/build.sh outputs`) rewrites every file, if only with new timestamps, and picks up later changes to the generator's scripts (the JLC BOM's comments, the route report). So regenerate it when you change the board, not otherwise.

## Changing the board

**The board in this repository is the one the REV 2 production batch was ordered from.** The generator (`board/generator/`) builds it: a full `board/generator/build.sh` lays out this board.

So there are two ways to change the board:
- **In KiCad, by hand:** edit the board, then run `board/generator/build.sh outputs`. That rebuilds `board/output/` (the gerbers, JLC's BOM and CPL, the renders, the reports) and `board/board.json` from the board as it is, without touching the layout. This is quick for small changes, but afterwards the generator no longer matches your board.
- **Through the generator:** change `board/generator/design.py` / `gen_pcb.py` and run a full `board/generator/build.sh`. This is better for bigger changes, and the result stays reproducible.

The generator lays the board out in these steps:
1. The schematic and parts come from `design.py`.
2. `gen_pcb.py` lays some tracks by hand: the pogo tongue, the power paths, the I²C lines and the header tracks. It also applies the corner cuts from the board's final hand touch-up (`HAND_CH`: long 45° diagonals instead of short chamfers, set per corner).
3. Freerouting routes the rest.
4. `touchup.py` tidies the router's tracks the same way. It leaves the hand-laid ones alone.

Freerouting's part depends on everything else on the board. Add a part, and the router's tracks can come out differently, while the hand-laid ones stay as they are. Check the result in KiCad before you order.

For a bigger change through the generator:

A new part needs an entry in each of these places. If one is missing, the build stops and says which.
- `board/generator/design.py`: `PARTS` (symbol, value, footprint), `CONN` (its pins' nets) and, for JLC to place it, `LCSC` (the LCSC part number);
- `board/generator/gen_sch.py`: `PLACE`, its position on the schematic sheet;
- `board/generator/gen_pcb.py`: `POS`, its position and side on the board (and the tracks to it, if they shouldn't be left to the router);
- `board/generator/gen_boardinfo.py`: `KIT_USE`, if it takes a GPIO, so that `board/board.json` no longer lists that GPIO as free;
- `board/generator/gen_pcb.py`: `REF_FAB`, if its reference should go on the fabrication layer instead of the silkscreen (where the board has no room for it).

If a new part has no LCSC number, the JLC files leave it out and the build prints a warning.

For quick checks without the router:
- `board/generator/build.sh sch` writes the schematic and runs ERC and the netlist check.
- `board/generator/build.sh place` also writes the board, with every part placed but **unrouted, over the board**. It only does so once every part has a position; a failed run leaves the board as it was. It then lists any shorts or clearance errors against the hand-laid tracks. Run it with your work committed, and `git checkout` the board afterwards.

The easiest way to run the generator needs only Docker (on Linux, usable without sudo). `board/generator/build-docker.sh` takes the same arguments as `build.sh` (`outputs`, `sch`, `place`, or none for a full build) and runs it in an image with KiCad 10, its libraries and 3D models, Java 25, Freerouting 2.4.1 and zip (`board/generator/docker/Dockerfile`). The first run builds the image: about 6 GB, five minutes. KiCad's own image is for x86-64 only, so on an Apple Silicon Mac it runs emulated and slower; there, the native KiCad app is the better choice. Tested on Ubuntu 24.04: `outputs` gives the same files as on macOS, and a full build routes the board with a clean DRC in about seven minutes.

Without Docker, the full build needs:
- KiCad 10. On macOS it finds the app in /Applications (or `KICAD_APP`). On Linux, set `KICAD_SHARE` to KiCad's stock libraries (e.g. `/usr/share/kicad`), with the 3D models installed. Also set `KICAD_CLI` / `KICAD_PYTHON` if `kicad-cli` and a Python that can import `pcbnew` aren't the defaults. Start KiCad once first, so that it sets up its default symbol and footprint library tables; without them, ERC and DRC report every stock symbol and footprint as a library issue;
- Java 25 or later, and the Freerouting 2.4.1 jar (from [Freerouting's releases](https://github.com/freerouting/freerouting/releases)) in `FREEROUTING_JAR`;
- `zip`, for the gerber archives;
- for the cover, `pip install cadquery-ocp` (not in the Docker image; needed only to change the cover).

A full `board/generator/build.sh` lays the board out again. The hand-laid tracks go where `gen_pcb.py` places them, and Freerouting re-routes the rest (see above). `board/generator/build.sh outputs` only regenerates `board/output/` and `board/board.json` from the current board, whichever way it was made. It deletes what's in `board/output/` first.

A part you add in KiCad by hand needs an entry in `board/generator/design.py` too, even though you don't run the generator's layout. `build.sh outputs` takes the parts, their nets and their LCSC numbers from there (`PARTS`, `CONN`, `LCSC`). It takes only their positions from the board.
- Without an `LCSC` entry, JLC's files leave the part out.
- JLC's files also stop if a part listed in `LCSC` isn't on the board.
- `board/board.json` lists a GPIO as free unless `KIT_USE` in `board/generator/gen_boardinfo.py` names it. So add a new part's GPIO there.

The board's checks, from the last build:
- ERC: 0 errors, 0 warnings (`board/output/common/erc_report.txt`).
- DRC: 0 violations, 0 unconnected, 0 schematic-parity issues (`board/output/common/drc_report.txt`).
- Routing: no 90° corners, off-45° segments or diagonal pad entries (`board/output/common/route_report.md`).

The revision is `BOARD_REV` in `board/generator/design.py`, and it's printed on the back of the board. Bump it for every board you send to fabrication.

## Where new parts can go

The board has no prototyping area, and some space that looks empty isn't. Hand-laid tracks run under the module and along the band south of the Pico: INT, SDA and SCL run in rows just below its south pads, out to the pogo tongue.

On REV 1 the free spot for a small part was the corner west of SW1, above the "TOH DEVKIT" text. On REV 2 the Qwiic jumpers, their test pads and the small Jolla logo sit there, so look for room before you plan a part. `board/generator/build.sh place` reports shorts and clearance errors against the hand-laid tracks, so try a position there before routing. Whether the router can then reach that corner from the north row on the top layer alone hasn't been tried (GP2 / GP3, for an I²C1 part). The full build will tell.

**The phone's antennas** are along its bottom edge, below the main board. That's why only the narrow pogo tongue goes down there, with no ground pour. On a board or cover of your own, keep metal, magnets, coils and ground planes out of that area (TOH y beyond about 135.5 mm).

A temperature sensor on the board reads warm. The Pico and the 3.3 V regulator (U7) heat it, and a cover over it traps the heat. Put it at the board's edge, away from U7 and the Pico, or off the board on a short cable.

## Designing your own TOH board

The devkit is meant to be outgrown. On the phone's side, a board of your own needs what this one has on its pogo tongue (see the schematic, `board/output/common/toh_pico2_dev2_schematic.pdf`):
- the pogo pads, as `board/lib/toh_pico2_dev2.pretty/TOH_Pogo_JP2601.kicad_mod`, on the side facing the phone;
- the ID resistor (10 kΩ 1 % for an 8-bit addressed TOH memory);
- the TOH memory: an EEPROM at 0x50, powered from the phone's 5 V (here U5, a 24C16, with its own 3.3 V regulator U6);
- INT held low by default, raised only by your circuit and never above 1.8 V (here R22, R21 and U8);
- ESD protection on each pogo line, and no pull-ups on the I²C lines.

Then follow the JP2601 documentation and [WARNINGS.md](WARNINGS.md). Two rules matter most:
- Nothing may feed the phone's I²C, INT or 5 V pins while its 5 V is off. Pin 1, the charging input, is the one pin meant to take power from the cover.
- Nothing but GND goes on a layer that the phone's battery plate touches.

The phone's mechanical limits are at the top of `board/generator/gen_pcb.py` ("TOH constraints"), in TOH coordinates (mm, from the back's top-left corner). They cover:
- the back's size;
- the screw inserts (`SCREWS`);
- the pogo pins (`POGO_PIN1`);
- the camera window (`CAMERA`) and sensor (`SENSOR`);
- the side buttons and privacy switch (`BUTTONS_Y`, `SWITCH_Y`);
- the edge keep-out.

`board/board.json` has this board's outline, holes and height limit. The simplest start is a copy of this project with the Pico and its sockets swapped for your circuit, keeping the pogo tongue as it is.

## The cover (optional)

The kit has no cover. `board/mech/` holds a 3D-printable cover design for you to adapt, kept in step with the board: see [board/mech/README.md](../board/mech/README.md).
