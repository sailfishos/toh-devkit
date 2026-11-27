"""Single source of truth for the TOH version: parts, footprints, nets.

The Other Half devkit board for the Jolla Phone (2026), JP2601 TOH interface (rev PICO-DEV2-1).
- Host: a Raspberry Pi Pico 2 (RP2350A, flash, regulator and crystal on the module), soldered flat
  onto the board by its castellated edge: by JLC in the with-pico2 kit variant (U1, LCSC C41407547),
  or by hand in the without-pico2 one.
- Phone interface: pogo pads, 10 k ID resistor, INT through Q1, one TVS per pogo line. The TOH memory at 0x50 is a real
  24C16 EEPROM (U5) on the pogo tongue with its own 3.3 V LDO (U6); the RP2350 is an I2C target on I2C0, off 0x50-0x57.
- Pico 2 pins: GP20/GP21 I2C0 (phone; the firmware's target at 0x58); INT on GP19. VSYS from the phone's 5 V through a
  Schottky diode (D1). The Pico's 3V3(OUT) is unused: J2's 3V3 is the board's own
  buck (U7, up to 1 A) from VSYS, so it works without a Pico and D1 keeps it from feeding the phone.
"""

PROJECT = "toh_pico2_dev2"
BOARD_REV = "1"                 # printed on the board (a revision, not a date); the schematic's rev PICO-DEV2-1
LIB = "toh_pico2_dev2"          # project-local symbols + footprints
R0603 = "Resistor_SMD:R_0603_1608Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"

PARTS = {
    # ---- phone interface --------------------------------------------------------
    "J10": (f"{LIB}:TOH_Pogo_JP2601", "TOH pogo pads", f"{LIB}:TOH_Pogo_JP2601", {}),
    "R20": ("Device:R", "10k 1%", f"{LIB}:R_0603_1608Metric_NoSilk", {"Note": "1% needed: the phone reads the ID from it. TOH ID: 8-bit addressed memory (256-byte blocks) at 0x50: U5"}),
    "R21": ("Device:R", "2.7k 1%", R0603, {"Note": "INT pull-up from U6's 3.3 V (3V3_MEM, on the phone's 5 V only): with R22 1.65 V (1.60-1.70 V with U6's 2% and 1% parts; spec max 1.8 V)"}),
    "R22": ("Device:R", "2.7k 1%", R0603, {"Note": "1% needed (divider with R21). INT pull-down (spec: 1k..2.7k)"}),
    "Q1": ("Transistor_FET:AO3400A", "AO3400A", "Package_TO_SOT_SMD:SOT-23",
           {"MPN": "AO3400A", "Note": "pulls INT low while its gate is high: R26 holds the gate high while GP19 is released, and GP19 pulled low asserts INT (GP19 is never driven high). "
                                     "Vth 0.65-1.45 V, so it clamps INT early while the phone's 5 V ramps up. "
                                     "INT's high level comes only from the phone's 5 V (through U6), so nothing drives the INT pin of an unpowered phone"}),
    "R26": ("Device:R", "10k", R0603, {"Note": "Q1's gate pull-up from the TOH memory's 3.3 V (U6, from the phone's 5 V): holds Q1 on (INT low, the spec's default) "
                                                  "from the moment the phone's 5 V appears, before the Pico runs, unflashed or not fitted; GP19 overrides it. "
                                                  "U6's output follows its input up to 3.3 V, so the gate rises with the 5 V"}),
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
    "R23": ("Device:R", "10k", R0603, {"Note": "phone 5 V sense divider, top: +5V -> P5V_SENSE (GP28)"}),
    "R24": ("Device:R", "10k", R0603, {"Note": "phone 5 V sense divider, bottom: ~2.5 V on GP28 while the phone supplies 5 V, 0 V when it doesn't (USB alone)"}),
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
    "JP2": ("Jumper:SolderJumper_2_Open", "SCL-GP27", "Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm",
            {"Note": "solder jumper, open as delivered: closed, the phone's SCL on GP27 / J7 pin 2"}),
    "J2": ("Connector_Generic:Conn_01x03", "3V3 / GND / VSYS", "Connector_PinSocket_2.54mm:PinSocket_1x03_P2.54mm_Vertical_SMD_Pin1Right",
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
    "SW1": ("Switch:SW_Push", "TS-1109S-C-H", f"{LIB}:SW_Push_4.5x4.5mm_H7mm_SMD_TS-1109S",
            {"MPN": "TS-1109S-C-H", "Manufacturer": "XKB Connection",
             "Note": "the cover's button: GP16 to GND (internal pull-up). 4.5 x 4.5 mm, 7 mm tall: 1.9 mm through the cover's plate"}),
    "SW2": ("Switch:SW_Push", "TS-1109S-C-H", f"{LIB}:SW_Push_4.5x4.5mm_H7mm_SMD_TS-1109S",
            {"MPN": "TS-1109S-C-H", "Manufacturer": "XKB Connection",
             "Note": "the Pico's reset: RUN (pin 30) to GND. Through a window in the cover, like SW1; with BOOTSEL (also reachable through the cover) held, it restarts into the USB bootloader"}),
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
    "C8": ("Device:C", "22uF", "Capacitor_SMD:C_0805_2012Metric", {"Note": "U7 output (the 3V3 on J2)"}),
    "R28": ("Device:R", "150k 1%", f"{LIB}:R_0603_1608Metric_NoSilk", {"Note": "1% needed: sets the 3.3 V (0.6 V x (1 + 150k / 33k) = 3.33 V). U7 feedback, top"}),
    "R29": ("Device:R", "33k 1%", R0603, {"Note": "1% needed (divider with R28). U7 feedback, bottom"}),
    "J4": ("Connector_Generic:Conn_01x02", "GND / CHG", f"{LIB}:PadPair_P3.3mm_SMD_2.2x1.8",
           {"Note": "the phone's charging input (pogo pin 1, power INTO the phone) and GND, on the pogo tongue: "
                    "for battery-extender / Qi experiments. Check the JP2601 limits before feeding it"}),
}

# no bench pads: the Pico's own USB powers the board without a phone.
# SWD, RUN, BOOTSEL and USB are on the Pico itself.
TESTPADS = []
for i, n in enumerate(TESTPADS, 1):
    PARTS[f"TP{i}"] = ("Connector:TestPoint", n, "TestPoint:TestPoint_Pad_D1.0mm", {})

# the Pico's north row (pins 1-20), all on J5 / J6's female headers
PICO_NORTH = {'1': 'GP0', '2': 'GP1', '3': 'GND', '4': 'GP2', '5': 'GP3', '6': 'GP4', '7': 'GP5', '8': 'GND', '9': 'GP6', '10': 'GP7', '11': 'GP8', '12': 'GP9', '13': 'GND', '14': 'GP10', '15': 'GP11', '16': 'GP12', '17': 'GP13', '18': 'GND', '19': 'GP14', '20': 'GP15'}

CONN = {
    # phone interface (pogo pads numbered as on the phone, seen from behind)
    "J10": {"1": "CHG_IN", "2": "GND", "3": "TOH_ID", "4": "TOH_INT", "5": "I2C_SCL", "6": "I2C_SDA", "7": "+5V"},
    "R20": {"1": "TOH_ID", "2": "GND"},
    "R21": {"1": "3V3_MEM", "2": "TOH_INT"},
    "Q1": {"1": "INT_DRV", "2": "GND", "3": "TOH_INT"},             # G, S, D
    "R22": {"1": "TOH_INT", "2": "GND"},
    "R26": {"1": "3V3_MEM", "2": "INT_DRV"},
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
           "25": "INT_DRV",     # GP19 -> Q1's gate: high = INT not asserted
           **PICO_NORTH},       # pins 1-20 (GP0-GP15, GND): to J5 / J6's female headers
    "D1": {"1": "VSYS", "2": "+5V"},
    "U5": {"1": "I2C_SCL", "2": "GND", "3": "I2C_SDA", "4": "3V3_MEM", "5": "GND"},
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
    "J3": {"1": "GND", "2": "+3V3", "3": "I2C_SDA", "4": "I2C_SCL", "MP": "GND"},   # Qwiic, north to south
    "J5": {n: PICO_NORTH[n] for n in map(str, range(1, 11))},        # pin n = the Pico's pin n
    "J6": {str(n - 10): PICO_NORTH[str(n)] for n in range(11, 21)},  # pin n = the Pico's pin n + 10
    "J4": {"1": "GND", "2": "CHG_IN"},                              # west to east
    "SW1": {"1": "GP16", "2": "GND"},
    "SW2": {"1": "RUN", "2": "GND"},                                # each pin is a pair of pads (one per side)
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
# ref -> LCSC/JLC part number. Parts not listed (Pico, pogo pads) are not assembled.
LCSC = {
    "R20": "C25804", "R23": "C25804", "R24": "C25804",   # 10k 1% 0603 (basic)
    "R21": "C13167",                       # 2.7k 1% 0603 (basic, as R22)
    "R22": "C13167",                       # 2.7k 1% 0603 (basic)
    "R26": "C25804",                       # 10k 1% 0603 (basic)
    "Q1": "C20917",                        # AO3400A SOT-23 (basic)
    "D1": "C8678",                         # SS34 SMA, 3 A 40 V (basic)
    "D3": "C475685", "D4": "C475685", "D5": "C475685", "D6": "C475685",   # ESD5Z5.0 SOD-523 TVS (extended)
    "U5": "C5263774",                      # FT24C16A-KLR-T 24C16 EEPROM SOT-23-5 (extended)
    "U6": "C5446",                         # XC6206P332MR-G 3.3 V LDO SOT-23 (basic)
    "C5": "C15849", "C6": "C15849",        # 1 uF 50 V X5R 0603 (basic)
    # 2.54 mm SMD female headers, 8.5 mm, staggered feet at +-1.65 mm (KiCad's _SMD_Pin1Right pattern; JLC's
    # own footprints checked 2026-11-16): HX PM2.54-1xNP TP H8.5-YQ, extended parts
    "J2": "C46635839", "J7": "C46635839",  # 1x3
    "J1": "C160389",                       # JST BM03B-SRSS-TB, 3-pin SH top entry (extended)
    "J3": "C160404",                       # JST SM04B-SRSS-TB, Qwiic (extended)
    "J5": "C46635846", "J6": "C46635846",  # 1x10
    "SW1": "C318908", "SW2": "C318908",                      # TS-1109S-C-H 4.5x4.5x7 mm SMD tactile switch, extended
    "D2": "C2286",                         # KT-0603R red 0603 LED (basic)
    "R25": "C21190",                       # 1k 1% 0603 (basic)
    # the 3.3 V buck (2026-11-23 stock: U7 465k, L1 130k)
    "U7": "C141836",                       # TLV62569DBVR SOT-23-5 (extended)
    "L1": "C135262",                       # SMNR4020-2.2UH 4x4x2 mm, 3.4 A (extended)
    "C7": "C15850",                        # 10 uF 25 V X5R 0805 (basic)
    "C8": "C45783",                        # 22 uF 25 V X5R 0805 (basic)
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
# - TS-1109S C318908 (SW1): symmetric, any of 0 / 180 works
JLC_ROT = {r"^LED_0603": 180, r"^SOT-23-6": 180, r"^SOT-23(-3)?$": 180, r"^SOT-23-5$": 270, r"^PinSocket_1x\d+_P2\.54mm_Vertical_SMD": 270}
JLC_ORIGIN = {}
