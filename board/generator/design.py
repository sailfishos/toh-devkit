"""Single source of truth for the TOH version: parts, footprints, nets.

The Other Half devkit board for the Jolla Phone (2026), JP2601 TOH interface (rev PICO-DEV2-2).
- Host: a Raspberry Pi Pico 2 (RP2350A, flash, regulator and crystal on the module), soldered flat
  onto the board by its castellated edge: by JLC in the with-pico2 kit variant (U1, LCSC C41407547),
  or by hand in the without-pico2 one.
- Phone interface: pogo pads, 10 k ID resistor, INT (R22 to GND, driven high only through U8), one TVS per pogo line. The TOH memory at 0x50 is a real
  24C16 EEPROM (U5) on the pogo tongue with its own 3.3 V LDO (U6); the RP2350 is an I2C target on I2C0, off 0x50-0x57.
- Pico 2 pins: GP20/GP21 I2C0 (phone; the firmware's target at 0x58); INT on GP19. VSYS from the phone's 5 V through a
  Schottky diode (D1). The Pico's 3V3(OUT) is unused: J2's 3V3 is the board's own
  buck (U7, up to 1 A) from VSYS, so it works without a Pico and D1 keeps it from feeding the phone.
"""

PROJECT = "toh_pico2_dev2"
BOARD_REV = "2"                 # printed on the board (a revision, not a date); the schematic's rev PICO-DEV2-2. REV 2: the INT fix (U8), flat buttons, room for the iron
LIB = "toh_pico2_dev2"          # project-local symbols + footprints
R0603 = "Resistor_SMD:R_0603_1608Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"

PARTS = {
    # ---- phone interface --------------------------------------------------------
    "J10": (f"{LIB}:TOH_Pogo_JP2601", "TOH pogo pads", f"{LIB}:TOH_Pogo_JP2601", {}),
    "R20": ("Device:R", "10k 1%", f"{LIB}:R_0603_1608Metric_NoSilk", {"Note": "1% needed: the phone reads the ID from it. TOH ID: 8-bit addressed memory (256-byte blocks) at 0x50: U5. "
                                                                                 "REV 2: out of the TVS row, below the lane vias with room round it to lift it; R30 beside it takes an 0805 of your own value"}),
    "R30": ("Device:R", "DNP (ID, 0805)", "Resistor_SMD:R_0805_2012Metric", {"Note": "not fitted: a larger footprint in parallel with R20, for your own ID resistor (lift R20 first). "
                                                                                     "The phone reads the TOH type from the ID resistor (JP2601)"}),
    # INT (REV 2): low by default through R22 alone, high only while the Pico drives U8's enable. REV 1's
    # R21 pull-up held INT high unless Q1 held it low, so INT rose at every power-up (against JP2601, and it broke
    # Symbiosis's retry limit). U8 is off in every state the Pico isn't deliberately asserting: unpowered, while
    # the phone's 5 V ramps, Pico absent / unflashed / unpowered (its GP19 clamp pulls OE down), boards without a Pico.
    "R21": ("Device:R", "2.7k 1%", R0603, {"Note": "INT series resistor from U8's output: with R22 INT is 1.65 V while U8 drives (1.60-1.70 V with U6's 2% and 1% parts; spec max 1.8 V)"}),
    "R22": ("Device:R", "2.7k 1%", R0603, {"Note": "1% needed (divider with R21). INT pull-down (spec: 1k..2.7k, a resistor: a FET doesn't work): INT's resting state, and how the phone sees the TOH attach"}),
    "U8": ("74xGxx:74LVC1G126", "SN74LVC1G126DBVR", "Package_TO_SOT_SMD:SOT-23-5",
           {"MPN": "SN74LVC1G126DBVR", "Manufacturer": "Texas Instruments",
            "Note": "INT driver: single buffer, 3-state, active-high enable. A and OE both on GP19 (INT_DRV): GP19 high = output high = INT asserted, "
                    "GP19 low / released = output off (R26 holds OE low). Powered from 3V3_MEM (the phone's 5 V only); I_off: its output floats while unpowered"}),
    "C9": ("Device:C", "100nF", C0603, {"Note": "U8 supply"}),
    "R26": ("Device:R", "4.7k 1%", R0603, {"Note": "U8's enable pull-down (INT_DRV to GND): INT off unless the Pico drives GP19 high. "
                                                    "At most 8.2k, against the RP2350's GPIO input erratum (E9)"}),
    # ---- the TOH memory as a real chip on the pogo tongue (the 10 k ID's 8-bit addressed memory, 256-byte
    # blocks): a 24C16 answering at 0x50-0x57, powered by its own 3.3 V regulator from the phone's 5 V, so
    # the phone reads the descriptor whether or not the Pico runs. The Pico's protocol moves off 0x50-0x57.
    "U5": ("Memory_EEPROM:AT24CS16-STUM", "FT24C16A-KLR-T", "Package_TO_SOT_SMD:SOT-23-5",
           {"MPN": "FT24C16A-KLR-T", "Manufacturer": "FMD (Fremont Micro Devices)",
            "Note": "16 Kbit I2C EEPROM, 0x50-0x57 (8 x 256-byte blocks): the JTOH descriptor. Pinout 1 SCL, 2 GND, 3 SDA, 4 VCC, 5 WP "
                    "(JLC's own symbol for C5263774; the AT24CS16 symbol's is the same). WP to GND: writable"}),
    "U6": ("Regulator_Linear:XC6206PxxxMR", "XC6206P332MR", "Package_TO_SOT_SMD:SOT-23-3",
           {"MPN": "XC6206P332MR-G", "Manufacturer": "Torex", "Note": "3.3 V for the TOH memory (U5) from the phone's 5 V; 1 GND, 2 VOUT, 3 VIN"}),
    "C5": ("Device:C", "1uF", C0603, {"Note": "U6 input"}),
    "C6": ("Device:C", "1uF", C0603, {"Note": "U6 output / U5 supply"}),
    # ---- Raspberry Pi Pico 2, castellated, soldered flat. Seen from above with its USB end at the
    # top of the TOH: pins 1-20 down its left-hand side, 21-40 up its right-hand side.
    "U1": (f"{LIB}:RaspberryPi_Pico2", "Raspberry Pi Pico 2", f"{LIB}:RaspberryPi_Pico2_SMD_Castellated",
           {"MPN": "SC1631 (Raspberry Pi Pico 2)", "Manufacturer": "Raspberry Pi",
            "Note": "hand-soldered by its castellated edge after assembly, or placed by JLC (the with-pico2 variant)"}),
    "D1": ("Device:D_Schottky", "SS34", "Diode_SMD:D_SMA",
           {"MPN": "SS34", "Note": "+5V -> VSYS: the Pico's own USB (VBUS -> VSYS) can't feed the phone's 5 V pin. 3 A: the phone's 5 V "
                                   "is 1 A by its software limit, but its hardware gives 2 A"}),
    "R23": ("Device:R", "4.7k", R0603, {"Note": "phone 5 V sense divider, top: +5V -> P5V_SENSE (GP28)"}),
    "R24": ("Device:R", "4.7k", R0603, {"Note": "phone 5 V sense divider, bottom: ~2.5 V on GP28 while the phone supplies 5 V, 0 V when it doesn't (USB alone). "
                                              "4.7k since REV 2 (was 10k): RP2350 erratum E9 can latch a digital input high when it is held low only "
                                              "through more than about 8.2 kOhm, and GP28 would then read 'phone on' with the phone off"}),
    # ESD on the pogo lines (exposed when the TOH is off the phone): one TVS diode per line, each line running straight
    # through its diode's pad (2026-11-23: replaces SRV05-4, whose pinout can't tap four parallel lines on one layer with
    # straight pad entries). Cathode on the line, anode to GND; VRWM 5 V, breakdown >= 6.2 V (the phone's 5 V is <= 5.25 V).
    # About 80 pF each: fine for the 400 kHz I2C bus (budget 400 pF).
    **{ref: ("Device:D_Zener", "ESD5Z5.0", f"{LIB}:D_SOD-523_NoSilk",
             {"MPN": "ESD5Z5.0", "Note": f"ESD on the pogo {line} line: cathode on the line, anode to GND"})
       for ref, line in (("D3", "INT"), ("D4", "SDA"), ("D5", "SCL"), ("D6", "+5V"))},
    # ---- 2.54 mm SMD female headers (facing up like the Pico; hand-soldered, not assembled by JLC):
    # SWD in the corner west of the Pico, power (J2) in line with its top pad row
    # SWD: Raspberry Pi's 3-pin debug connector (JST SH, top entry, as on the Pico H): the Debug Probe's
    # JST cable plugs straight in, from above through the cover's window. Pin 1 SC (SWCLK), 2 GND, 3 SD (SWDIO) per
    # Raspberry Pi's 3-pin Debug Connector Specification
    "J1": ("Connector_Generic_MountingPin:Conn_01x03_MountingPin", "SWD", "Connector_JST:JST_SH_BM03B-SRSS-TB_1x03-1MP_P1.00mm_Vertical",
           {"MPN": "BM03B-SRSS-TB", "Manufacturer": "JST",
            "Note": "SWCLK, GND, SWDIO from the Pico's debug pads (D1-D3), mounting pads to GND. For jumper wires, solder to the Pico's own SWD pads"}),
    "J7": ("Connector_Generic:Conn_01x03", "GND / GP27 / GP26", f"{LIB}:PinSocket_1x03_P2.54mm_Vertical_SMD_Pin1Right_NoSilk",
           {"Note": "the Pico's two free ADC inputs, GP26 (ADC0) and GP27 (ADC1), with GND, south of the Pico."}),
    # J7 as the phone's I2C: closing these puts SDA / SCL on J7's GP26 / GP27 pins, for a board
    # without a Pico (wire an MCU to J7), or to give the Pico its second I2C block (I2C1: GP26 SDA, GP27 SCL) on the
    # phone's bus. Open as delivered: no BOM line, nothing to assemble.
    "JP1": ("Jumper:SolderJumper_2_Open", "SDA-GP26", "Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm",
            {"Note": "solder jumper, open as delivered: closed, the phone's SDA on GP26 / J7 pin 3"}),
    # JP3 (REV 2): bridged as made, in U5's SDA. Cut the bridge to take the TOH memory off the phone's
    # bus (it can then never answer or hold SDA), e.g. to answer at 0x50 from the Pico instead. Cut-only in practice: it sits
    # 0.35 mm from U5's SCL / GND pins, so a short wire puts it back, not a blob of solder (review, 2026-12-08). SDA rather than SCL: a U5 without SDA can't touch the bus whatever it sees.
    "JP3": ("Jumper:SolderJumper_2_Bridged", "MEM", f"{LIB}:SolderJumper-2_P1.3mm_Bridged_Pad0.9x0.9mm",
            {"Note": "solder jumper, bridged as delivered: U5's SDA on the phone's bus. Cut the bridge to take the TOH memory off the bus "
                     "(e.g. to answer at 0x50 from the Pico). Put it back with a short wire, not a blob: U5's SCL / GND pins are 0.35 mm away"}),
    # JP4 / JP5 (REV 2): bridged as made, in the Qwiic connector's SCL / SDA between J3 and the phone's
    # bus. Cut both to take the Qwiic port off the phone's bus and wire its test pads (TP1 SDA, TP2 SCL, the J3 side)
    # to a Pico I2C pair instead: for Qwiic devices that need clock stretching (the phone can't), or to keep a
    # breakout's pull-ups off the phone's bus. A blob of solder across each puts it back.
    "JP4": ("Jumper:SolderJumper_2_Bridged", "QW-SCL", f"{LIB}:SolderJumper-2_P1.3mm_Bridged_Pad0.9x0.9mm",
            {"Note": "solder jumper, bridged as delivered: the Qwiic connector's SCL on the phone's bus. Cut it (and JP5) to use Qwiic from the Pico (TP2)"}),
    "JP5": ("Jumper:SolderJumper_2_Bridged", "QW-SDA", f"{LIB}:SolderJumper-2_P1.3mm_Bridged_Pad0.9x0.9mm",
            {"Note": "solder jumper, bridged as delivered: the Qwiic connector's SDA on the phone's bus. Cut it (and JP4) to use Qwiic from the Pico (TP1)"}),
    "JP2": ("Jumper:SolderJumper_2_Open", "SCL-GP27", "Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm",
            {"Note": "solder jumper, open as delivered: closed, the phone's SCL on GP27 / J7 pin 2"}),
    "J2": ("Connector_Generic:Conn_01x03", "3V3 / GND / VSYS", f"{LIB}:PinSocket_1x03_P2.54mm_Vertical_SMD_Pin1Right",   # KiCad's, its model scaled to the socket's height (gen_lib.py)
           {"Note": "power for circuits off the headers, in line with the Pico's top pad row: 3V3 from U7 (up to 1 A, also without a Pico), "
                    "GND in the middle (a plug one pin off can't join 3V3 to VSYS), and VSYS (the phone's 5 V after D1, or USB), named as the Pico's pin 39"}),
    # Qwiic (SparkFun's I2C connector: JST SH 1.0 mm, 4 pins, 3.3 V) on the phone's bus, at the board's west edge, plugged
    # through a slot in the cover's west wall: sensors and the like on the phone's bus without soldering, with
    # or without the Pico (the phone is the bus's only controller; the Pico is a target, so they coexist off 0x50-0x58)
    "J3": ("Connector_Generic_MountingPin:Conn_01x04_MountingPin", "Qwiic", "Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal",
           {"MPN": "SM04B-SRSS-TB", "Manufacturer": "JST",
            "Note": "Qwiic: 1 GND, 2 3V3 (U7), 3 SDA, 4 SCL (the phone's bus), mounting pads to GND; side entry at the board's west edge"}),
    # J5 / J6: the Pico's north row as two 1x10 sockets end to end (JLC stocks no 1x20 SMD socket)
    "J6": ("Connector_Generic:Conn_01x10", "Pico pins 11-20", f"{LIB}:PinSocket_1x10_P2.54mm_Vertical_SMD_Butted",
           {"Note": "female header north of the Pico's north pad row (pins 11-20), 0.5 mm west of J5 (a gap between the two sockets), a track to each pad"}),
    "J5": ("Connector_Generic:Conn_01x10", "Pico pins 1-10", f"{LIB}:PinSocket_1x10_P2.54mm_Vertical_SMD_Butted",
           {"Note": "female header north of the Pico's north pad row (pins 1-10), clear of its soldering zone, "
                    "a track to each pad, in line with J2"}),
    # ---- the cover's own button and light, on GP16 / GP18 (the west end of the Pico's south row, no longer on a
    # header), in the band south of the Pico, both reaching through windows in the cover's plate.
    "SW1": ("Switch:SW_Push", "TS-1187A-B-A-B", f"{LIB}:SW_Push_5.1x5.1mm_H1.5mm_SMD_TS-1187A",
            {"MPN": "TS-1187A-B-A-B", "Manufacturer": "XKB Connection",
             "Note": "the cover's button: GP16 to GND (internal pull-up). 5.1 x 5.1 mm, 1.5 mm tall (flat): through the cover with a printed plunger"}),
    "SW2": ("Switch:SW_Push", "TS-1187A-B-A-B", f"{LIB}:SW_Push_5.1x5.1mm_H1.5mm_SMD_TS-1187A",
            {"MPN": "TS-1187A-B-A-B", "Manufacturer": "XKB Connection",
             "Note": "the Pico's reset: RUN (pin 30) to GND. Through the cover with a plunger, like SW1; with BOOTSEL (also reachable through the cover) held, it restarts into the USB bootloader"}),
    # REV 2 (2026-12-14): 100 nF across each button, against spurious resets / presses (the toh-jig needed one across its
    # reset button): RUN and GP16 hang on the RP2350's weak internal pull-ups, and a finger on the plunger is right there
    "C10": ("Device:C", "100nF", C0603, {"Note": "across SW2 (RUN to GND): no spurious resets from ESD or the phone's 5 V coming up"}),
    "C11": ("Device:C", "100nF", C0603, {"Note": "across SW1 (GP16 to GND): hardware debounce / noise filter, ~5 ms with the internal pull-up"}),
    "D2": ("Device:LED", "red", "LED_SMD:LED_0603_1608Metric",
           {"MPN": "KT-0603R", "Note": "the cover's light: GP18 high = on (about 1.3 mA through R25), seen through a window in the cover's plate"}),
    "R25": ("Device:R", "1k", R0603, {"Note": "D2's series resistor"}),
    # ---- 3.3 V for circuits on the headers (J2): the Pico's 3V3(OUT) (~300 mA,
    # gone without a Pico) was the only 3.3 V there. A buck from VSYS: it runs from the phone's 5 V (after D1) or the
    # Pico's USB, and D1 keeps anything on this rail from back-feeding the phone's 5 V pin.
    "U7": ("Regulator_Switching:TLV62569DBV", "TLV62569DBVR", "Package_TO_SOT_SMD:SOT-23-5",
           {"MPN": "TLV62569DBVR", "Manufacturer": "Texas Instruments",
            "Note": "3.3 V buck for J2, 2.5-5.5 V in, 2 A switch (the phone's 5 V, shared with the Pico, is the real limit: 1 A today by the phone's software, 2 A by its hardware). EN tied to VIN"}),
    "L1": ("Device:L", "2.2uH", f"{LIB}:L_4.0x4.0_H2.0_SMNR4020",
           {"MPN": "SMNR4020-2.2UH", "Note": "U7's inductor, 3.4 A saturation"}),
    "C7": ("Device:C", "10uF", "Capacitor_SMD:C_0805_2012Metric", {"Note": "U7 input"}),
    "C8": ("Device:C", "22uF", C0603, {"Note": "U7 output (the 3V3 on J2 / Qwiic). 0603 6.3 V since REV 2 (the 25 V 0805 cost ~9 cnt): "
                                           "TI's TLV62569 table 4 checks 22 uF with 2.2 uH and anticipates -50% bias derating; 10-47 uF allowed"}),
    "R28": ("Device:R", "150k 1%", f"{LIB}:R_0603_1608Metric_NoSilk", {"Note": "1% needed: sets the 3.3 V (0.6 V x (1 + 150k / 33k) = 3.33 V). U7 feedback, top"}),
    "R29": ("Device:R", "33k 1%", R0603, {"Note": "1% needed (divider with R28). U7 feedback, bottom"}),
    "J4": ("Connector_Generic:Conn_01x02", "GND / CHG", f"{LIB}:PadPair_P3.3mm_SMD_2.2x1.8",
           {"Note": "the phone's charging input (pogo pin 1, power INTO the phone) and GND, on the pogo tongue: "
                    "for battery-extender / Qi experiments. Check the JP2601 limits before feeding it"}),
}

# no bench pads: the Pico's own USB powers the board without a phone.
# SWD, RUN, BOOTSEL and USB are on the Pico itself.
TESTPADS = ["QW_SDA", "QW_SCL",         # REV 2: the Qwiic connector's side of JP5 / JP4, for jumper wires to the Pico
            "+3V3", "GND"]              # and the Qwiic port's 3V3 / GND above it, to wire your own I2C board without a Qwiic cable (review)
for i, n in enumerate(TESTPADS, 1):                       # REV 2 (review, 2026-12-09): 3V3 / GND as J4's GND / CHG wire pads (2.2 x 1.8)
    PARTS[f"TP{i}"] = ("Connector:TestPoint", n, f"{LIB}:WirePad_SMD_2.2x1.8" if n in ("+3V3", "GND") else "TestPoint:TestPoint_Pad_D1.5mm", {})

# the Pico's north row (pins 1-20), all on J5 / J6's female headers
PICO_NORTH = {'1': 'GP0', '2': 'GP1', '3': 'GND', '4': 'GP2', '5': 'GP3', '6': 'GP4', '7': 'GP5', '8': 'GND', '9': 'GP6', '10': 'GP7', '11': 'GP8', '12': 'GP9', '13': 'GND', '14': 'GP10', '15': 'GP11', '16': 'GP12', '17': 'GP13', '18': 'GND', '19': 'GP14', '20': 'GP15'}

CONN = {
    # phone interface (pogo pads numbered as on the phone, seen from behind)
    "J10": {"1": "CHG_IN", "2": "GND", "3": "TOH_ID", "4": "TOH_INT", "5": "I2C_SCL", "6": "I2C_SDA", "7": "+5V"},
    "R20": {"1": "TOH_ID", "2": "GND"},
    "R30": {"1": "TOH_ID", "2": "GND"},
    "R21": {"1": "INT_OUT", "2": "TOH_INT"},
    "R22": {"1": "TOH_INT", "2": "GND"},
    "U8": {"1": "INT_DRV", "2": "INT_DRV", "3": "GND", "4": "INT_OUT", "5": "3V3_MEM"},   # OE, A, GND, Y, VCC
    "C9": {"1": "3V3_MEM", "2": "GND"},
    "R26": {"1": "GND", "2": "INT_DRV"},
    # Raspberry Pi Pico 2 (pin numbers as on the module)
    "U1": {"3": "GND", "8": "GND", "13": "GND", "18": "GND", "23": "GND", "28": "GND", "33": "GND", "38": "GND",
           "39": "VSYS",        # from +5V through D1
           # 36 3V3(OUT): unused (J2's 3V3 is U7's; never tie the two)
           "34": "P5V_SENSE",   # GP28 / ADC2: phone 5 V present (R23 / R24 divider), so firmware drives INT only then
           "30": "RUN",         # the reset button SW2 to GND (the Pico pulls RUN up itself)
           "21": "GP16", "24": "GP18",   # the board's button SW1 / LED D2 (GP17, pin 22, left on its pad)
           "31": "GP26", "32": "GP27",   # ADC0 / ADC1, out to J7 south of the Pico
           "D1": "SWCLK", "D2": "GND", "D3": "SWDIO",   # debug pads, to the SWD pads (J1)
           # the phone bus on I2C0's GP20 / GP21: pins 26 / 27
           # are on the Pico's right-hand side, which faces the pogo tongue on this board
           "26": "I2C_SDA",     # GP20 I2C0 SDA: I2C target for the phone at 0x58 (U5 is the TOH memory at 0x50)
           "27": "I2C_SCL",     # GP21 I2C0 SCL
           # INT on GP19, pin 25, just west of SDA on the side facing the tongue
           "25": "INT_DRV",     # GP19 -> U8's enable and input: high = INT asserted (REV 1: low, through Q1)
           **PICO_NORTH},       # pins 1-20 (GP0-GP15, GND): to J5 / J6's female headers
    "D1": {"1": "VSYS", "2": "+5V"},
    "U5": {"1": "I2C_SCL", "2": "GND", "3": "MEM_SDA", "4": "3V3_MEM", "5": "GND"},   # SDA through JP3 (REV 2)
    "JP3": {"1": "I2C_SDA", "2": "MEM_SDA"},
    "U6": {"1": "GND", "2": "3V3_MEM", "3": "+5V"},
    "C5": {"1": "+5V", "2": "GND"},
    "C6": {"1": "3V3_MEM", "2": "GND"},                                 # K, A
    "R23": {"1": "+5V", "2": "P5V_SENSE"},
    "R24": {"1": "P5V_SENSE", "2": "GND"},
    "J1": {"1": "SWCLK", "2": "GND", "3": "SWDIO", "MP": "GND"},  # Raspberry Pi's debug connector pinout
    "J2": {"1": "+3V3", "2": "GND", "3": "VSYS"},
    "J7": {"1": "GND", "2": "GP27", "3": "GP26"},                  # pin 1 east (the socket turned so pins 1 / 3's pads face south): GP26, GP27, GND west to east                 # west to east; +3V3 is U7's rail
    "JP1": {"1": "I2C_SDA", "2": "GP26"},
    "JP2": {"1": "I2C_SCL", "2": "GP27"},
    "U7": {"1": "VSYS", "2": "GND", "3": "BUCK_SW", "4": "VSYS", "5": "BUCK_FB"},   # EN, GND, SW, VIN, FB
    "L1": {"1": "BUCK_SW", "2": "+3V3"},
    "C7": {"1": "VSYS", "2": "GND"},
    "C8": {"1": "+3V3", "2": "GND"},
    "R28": {"1": "+3V3", "2": "BUCK_FB"},
    "R29": {"1": "BUCK_FB", "2": "GND"},
    "J3": {"1": "GND", "2": "+3V3", "3": "QW_SDA", "4": "QW_SCL", "MP": "GND"},     # Qwiic, north to south; onto the phone's bus through JP5 / JP4
    "JP4": {"1": "I2C_SCL", "2": "QW_SCL"},
    "JP5": {"1": "I2C_SDA", "2": "QW_SDA"},
    "J5": {n: PICO_NORTH[n] for n in map(str, range(1, 11))},        # pin n = the Pico's pin n
    "J6": {str(n - 10): PICO_NORTH[str(n)] for n in range(11, 21)},  # pin n = the Pico's pin n + 10
    "J4": {"1": "GND", "2": "CHG_IN"},                              # west to east
    "SW1": {"1": "GP16", "2": "GND"},
    "SW2": {"1": "RUN", "2": "GND"},                                # each pin is a pair of pads (one per side)
    "C10": {"1": "RUN", "2": "GND"},
    "C11": {"1": "GP16", "2": "GND"},
    "R25": {"1": "GP18", "2": "LED_A"},
    "D2": {"1": "GND", "2": "LED_A"},                                # K, A
    # pogo-line ESD, one TVS per line (unidirectional, drawn as D_Zener: pin 1 cathode, pin 2 anode)
    "D3": {"1": "TOH_INT", "2": "GND"},
    "D4": {"1": "I2C_SDA", "2": "GND"},
    "D5": {"1": "I2C_SCL", "2": "GND"},
    "D6": {"1": "+5V", "2": "GND"},
}
for i, n in enumerate(TESTPADS, 1):
    CONN[f"TP{i}"] = {"1": n}
# None = deliberately unconnected (no-connect flag)
CONN = {r: {p: n for p, n in d.items() if n is not None} for r, d in CONN.items()}

POWER_NETS = {"+5V": "power:+5V", "GND": "power:GND", "+3V3": "power:+3V3"}

# ---- JLCPCB assembly (checked against JLC's parts library 2026-10-13) ---------------
# The 2.54 mm SMD sockets, all HanXia. J5 / J6 (1x10): the 8.5 mm YQ and ZQ have staggered feet that are mirror
# images (the datasheets' "B type, right front" and "A type, left front"; JLC's own footprints, 2026-12-07: YQ has
# pin 1's foot north with the row along x and pin 1 west, ZQ south), so each needs its own KiCad footprint
# (_SMD_Pin1Right / _SMD_Pin1Left); turning a part round doesn't swap them. The same +270 turn in the CPL fits both.
# REV 2: the 5 mm tall TP-YQ instead (B type, the same pads as H8.5-YQ), ending flush with
# the cover's top (5.1 mm above the board) rather than 3.4 mm through it, the board 3.4 mm lower in its box and
# less to lever a socket by. On 2026-12-07/08 JLC had H8.5-YQ 171 (85 boards), ZQ 1004 (502), TP-YQ 1664 (832).
# (ref, footprint pattern, description, body height mm)
SOCKETS_1X10 = {
    "YQ": ("C46635846", "Pin1Right", "HX PM2.54-1x10P TP H8.5-YQ", 8.5),   # brass contacts; REV 1
    "ZQ": ("C48641757", "Pin1Left", "HX PM2.54-1x10P TP H8.5-ZQ", 8.5),    # phosphor bronze contacts
    "YQ5": ("C42379201", "Pin1Right", "HX PM2.54-1x10P TP-YQ", 5.0),       # 5 mm; REV 2
}
SOCKET_1X10 = "YQ5"
# J2 / J7 (1x3): the 8.5 mm H8.5-YQ (REV 1) or the 5 mm TP-YQ (REV 2, 20k in stock). JLC's footprint for the 5 mm
# one has pin 1's foot on the other side from the datasheet's B type: for an odd pin count that is only a turn of
# 180 degrees (the feet land on the same pads), so its CPL turn is 180 more. Check it in JLC's placement preview.
# (LCSC, description, body height mm, extra CPL turn)
SOCKETS_1X3 = {
    "H8.5": ("C46635839", "HX PM2.54-1x3P TP H8.5-YQ", 8.5, 0),
    "H5": ("C42379196", "HX PM2.54-1x3P TP-YQ", 5.0, 180),
}
SOCKET_1X3 = "H5"

# Parts that are on the board but not fitted: KiCad's "do not populate" flag (schematic and footprint), so BOMs, placement files and renders leave them out
DNP = {"R30"}

# ref -> LCSC/JLC part number. Parts not listed (Pico, pogo pads) are not assembled.
LCSC = {
    "R20": "C25804",                                     # 10k 1% 0603 (basic)
    "R23": "C23162", "R24": "C23162",                    # 4.7k 1% 0603 (basic), as R26 (REV 2: below RP2350 E9's ~8.2k)
    "R21": "C13167",                       # 2.7k 1% 0603 (basic, as R22)
    "R22": "C13167",                       # 2.7k 1% 0603 (basic)
    "R26": "C23162",                       # 4.7k 1% 0603 (basic)
    "U8": "C7834",                         # SN74LVC1G126DBVR SOT-23-5 (extended)
    "C9": "C14663",                        # 100 nF 50 V X7R 0603 (basic)
    "C10": "C14663", "C11": "C14663",      # as C9: across SW2 / SW1
    "D1": "C8678",                         # SS34 SMA, 3 A 40 V (basic)
    "D3": "C475685", "D4": "C475685", "D5": "C475685", "D6": "C475685",   # ESD5Z5.0 SOD-523 TVS (extended)
    "U5": "C5263774",                      # FT24C16A-KLR-T 24C16 EEPROM SOT-23-5 (extended)
    "U6": "C5446",                         # XC6206P332MR-G 3.3 V LDO SOT-23 (basic)
    "C5": "C15849", "C6": "C15849",        # 1 uF 50 V X5R 0603 (basic)
    # 2.54 mm SMD female headers, 8.5 mm, staggered feet at +-1.65 mm (KiCad's _SMD_Pin1Right pattern; JLC's
    # own footprints checked 2026-11-16): HX PM2.54-1xNP TP(-H8.5)-YQ, extended parts. See SOCKET_1X10 / SOCKET_1X3
    "J2": SOCKETS_1X3[SOCKET_1X3][0], "J7": SOCKETS_1X3[SOCKET_1X3][0],  # 1x3
    "J1": "C160389",                       # JST BM03B-SRSS-TB, 3-pin SH top entry (extended)
    "J3": "C160404",                       # JST SM04B-SRSS-TB, Qwiic (extended)
    "J5": SOCKETS_1X10[SOCKET_1X10][0], "J6": SOCKETS_1X10[SOCKET_1X10][0],  # 1x10, two per board
    "SW1": "C318884", "SW2": "C318884",                      # TS-1187A-B-A-B 5.1x5.1x1.5 mm SMD tactile switch, JLC basic
    "D2": "C2286",                         # KT-0603R red 0603 LED (basic)
    "R25": "C21190",                       # 1k 1% 0603 (basic)
    # the 3.3 V buck (2026-11-23 stock: U7 465k, L1 130k)
    "U7": "C141836",                       # TLV62569DBVR SOT-23-5 (extended)
    "L1": "C135262",                       # SMNR4020-2.2UH 4x4x2 mm, 3.4 A (extended)
    "C7": "C15850",                        # 10 uF 25 V X5R 0805 (basic)
    "C8": "C59461",                        # 22 uF 6.3 V X5R 0603 (basic, $0.022; REV 1: C45783 25 V 0805, $0.092)
    "R28": "C22807",                       # 150k 1% 0603 (basic)
    "R29": "C4216",                        # 33k 1% 0603 (basic)
}
# The kit comes in two assembly variants, each with its own JLC BOM / CPL (build.sh: output/<variant>/,
# same gerbers): "without-pico2" (the Pico 2 is hand-soldered after assembly, or left off; its pads come
# pre-tinned) and "with-pico2" (JLC places and reflows the Pico 2 itself: C41407547, an extended part that
# needs JLC's Standard assembly and X-ray). The footprint carries Raspberry Pi's paste apertures either way.
PICO_LCSC = {"U1": "C41407547"}
JLC_VARIANTS = {"without-pico2": {}, "with-pico2": PICO_LCSC}
# rotation added to KiCad's for JLC's part models (footprint name regex -> degrees), checked
# against the footprints JLC itself uses for these LCSC parts (EasyEDA library, 2026-10-20):
# - SS34 C8678 (SMA; was B5819W, SOD-123, pad 1 left as KiCad's -> 0): check the cathode band in JLC's preview
# - Raspberry Pi Pico 2 C41407547 (the with-pico2 variant): not checked against JLC's model. In the preview the USB
#   end must point to the board's right edge, pin 1 (square pad) top right.
# Still check JLC's placement preview, especially U7, D1 (cathode band), D3-D6 and the sockets.
# - HX PM2.54-1xNP TP H8.5-YQ sockets (J2, J5, J6, J7): JLC's footprint has the row along x with pin 1 at
#   the west end, its foot north; KiCad's _SMD_Pin1Right has the row along y, pin 1's foot east -> -90
# - checked in JLC's placement preview on an earlier order: SOT-23 +180 (checked with a 2N7002 in Q1's place and
#   U6 XC6206; check Q1, now an AO3400A, again), SOT-23-5 (U5 FT24C16A) +270; D1 and the sockets were right
# - KT-0603R C2286 (D2): JLC's footprint has pad 1 on the right (+x), KiCad's LED_0603 pad 1 (cathode) on the
#   left -> +180, if JLC's pad 1 is the cathode: check the cathode mark in the preview
# - TS-1187A C318884 (SW1 / SW2): symmetric, 0 or 180; a 90-degree turn would join the rows (GP16 / RUN to GND
#   for good): check in the placement preview that the pin pairs run east-west
JLC_ROT = {r"^LED_0603": 180, r"^SOT-23-6": 180, r"^SOT-23(-3)?$": 180, r"^SOT-23-5$": 270, r"^PinSocket_1x\d+_P2\.54mm_Vertical_SMD": 270,
           r"^PinSocket_1x03_P2\.54mm_Vertical_SMD": SOCKETS_1X3[SOCKET_1X3][3]}   # added to the 270 above (every match adds)
JLC_ORIGIN = {}
