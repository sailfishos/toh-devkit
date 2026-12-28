"""Machine-readable board information for The Other Half devkit board: ../board.json.

For people's tools and AI coding agents writing wiring, firmware and app code
for the kit. Generated from the same sources as the board (design.py for parts
and nets, the routed .kicad_pcb for where things are), plus the electrical
facts below that live in the docs. Run by build.sh (outputs step); don't edit
board.json by hand.

Usage: gen_boardinfo.py BOARD.kicad_pcb OUT.json   (KiCad's Python: needs pcbnew)
"""
import json, os, re, sys
import pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design
from design import PARTS, CONN, LCSC, PICO_NORTH, SOCKETS_1X10, SOCKET_1X10, SOCKETS_1X3, SOCKET_1X3

pcb, out = sys.argv[1], sys.argv[2]
board = pcbnew.LoadBoard(pcb)
OX, OY = 100.0, 100.0                           # board origin -> TOH coordinates (gen_pcb.py T())


def toh(p):
    return [round(pcbnew.ToMM(p.x) - OX, 2), round(pcbnew.ToMM(p.y) - OY, 2)]


def fp(ref):
    return board.FindFootprintByReference(ref)


def pad_at(ref, num):
    """A pad's centre (TOH coordinates)."""
    q = [p for p in fp(ref).Pads() if p.GetNumber() == num][0]
    return toh(q.GetPosition())


def socket_pin_at(ref, num):
    """Where a socket's pin (its contact, on the row's centre line) is: the SMD feet alternate either side."""
    f = fp(ref)
    nums = sorted((p.GetNumber() for p in f.Pads()), key=int)
    a, b = pad_at(ref, nums[0]), pad_at(ref, nums[-1])
    c, q = toh(f.GetPosition()), pad_at(ref, num)
    return [q[0], c[1]] if abs(b[0] - a[0]) >= abs(b[1] - a[1]) else [c[0], q[1]]


# The Pico 2's pins (Raspberry Pi Pico 2 datasheet), by physical pin number
PICO = {
    "1": "GP0", "2": "GP1", "3": "GND", "4": "GP2", "5": "GP3", "6": "GP4", "7": "GP5", "8": "GND", "9": "GP6", "10": "GP7",
    "11": "GP8", "12": "GP9", "13": "GND", "14": "GP10", "15": "GP11", "16": "GP12", "17": "GP13", "18": "GND", "19": "GP14",
    "20": "GP15", "21": "GP16", "22": "GP17", "23": "GND", "24": "GP18", "25": "GP19", "26": "GP20", "27": "GP21", "28": "GND",
    "29": "GP22", "30": "RUN", "31": "GP26/ADC0", "32": "GP27/ADC1", "33": "AGND", "34": "GP28/ADC2", "35": "ADC_VREF",
    "36": "3V3(OUT)", "37": "3V3_EN", "38": "GND", "39": "VSYS", "40": "VBUS",
}
# what the kit itself uses each GPIO for (everything else is free for the developer)
KIT_USE = {
    "GP19": "INT_DRV: U8's enable and input (REV 2), push-pull. Drive HIGH = INT asserted, LOW = released; R26 4.7k holds it low "
            "before the firmware runs. Firmware feature rev2 (REV 1 boards: Q1's gate, open-drain, LOW asserts). "
            "Assert INT only after the phone has allowed it (the template: command 0x06).",
    "GP20": "I2C0 SDA: the phone's TOH bus (the Pico is a target at 0x58; never a controller)",
    "GP21": "I2C0 SCL: the phone's TOH bus",
    "GP28": "P5V_SENSE (ADC2): ~2.5 V while the phone supplies 5 V (R23/R24 4.7k/4.7k divider, below RP2350 erratum E9's ~8.2k), 0 V on USB alone",
    "GP16": "the board's button SW1 (see board_ui)",
    "GP18": "the board's LED D2 (see board_ui)",
}
# the board's own button and light, on GPIOs no header carries
BOARD_UI = {"GP16": "on-board button SW1 to GND: use the internal pull-up, pressed reads low",
            "GP18": "on-board LED D2 (red) through R25 1k to GND: drive high to light it (~1.3 mA)"}
TEMPLATE_USE = {"GP18": "the template firmware's LED (command 0x03 lights D2 and the Pico's own LED)",
                "GP16": "the template firmware's button (event 0x01 on a press)",
                "GP25": "the Pico 2's own LED (on the module)",
                "GP19": "the template raises INT (drives GP19 low) for a pending event, only after the phone's command 0x06 INT 1",
                "GP20": "the template's I2C target at 0x58",
                "GP21": "as GP20",
                "GP28": "the template reads it (READ) and raises INT only while it's high"}

# nets that carry a GPIO under another name
NET_GPIO = {"I2C_SDA": 20, "QWIIC_SDA": 20, "I2C_SCL": 21, "INT_DRV": 19, "P5V_SENSE": 28}

# headers: where each Pico pin / net comes out
headers = {}
for ref in ("J1", "J2", "J3", "J5", "J6", "J7", "J4"):
    f = fp(ref)
    pins = []
    for num in sorted((n for n in CONN[ref] if n.isdigit()), key=int):
        net = CONN[ref][num]
        entry = {"pin": int(num), "net": net, "at_mm": pad_at(ref, num) if ref in ("J4", "J3", "J1") else socket_pin_at(ref, num)}
        if re.fullmatch(r"GP\d+", net):
            entry["gpio"] = int(net[2:])
        elif net in NET_GPIO:
            entry["gpio"] = NET_GPIO[net]
        pins.append(entry)
    headers[ref] = {
        "name": PARTS[ref][1],
        "part": {"J4": "two bare 2.2 x 1.8 mm pads, 3.3 mm apart (solder wires)",
                 "J3": "JST SM04B-SRSS-TB (Qwiic / STEMMA QT), 1.0 mm, side entry at the board's west edge",
                 "J1": "JST BM03B-SRSS-TB, Raspberry Pi's 3-pin debug connector (as on the Pico H): 1 SWCLK, 2 GND, 3 SWDIO, top entry; the Debug Probe's JST cable plugs in"}.get(
                     ref, (f"{SOCKETS_1X10[SOCKET_1X10][2]}, 2.54 mm SMD female socket, {SOCKETS_1X10[SOCKET_1X10][3]:g} mm tall, facing up"
                           if ref in ("J5", "J6") else
                           f"{SOCKETS_1X3[SOCKET_1X3][1]}, 2.54 mm SMD female socket, {SOCKETS_1X3[SOCKET_1X3][2]:g} mm tall, facing up")),
        "lcsc": LCSC.get(ref),
        "assembled_by_jlc": ref in LCSC,
        "note": PARTS[ref][3].get("Note", "") + (" With JP1 / JP2 closed, pins 3 / 2 carry the phone's SDA / SCL." if ref == "J7" else ""),
        "pins": pins,
    }

def functions(n):
    """The RP2350's fixed peripheral functions on GPIO n (datasheet, "Function select"): SPI, UART, I2C, PWM.
    Every GPIO can also be driven by PIO. I2C0 is taken by the phone's bus (GP20 / GP21): the Pico has one
    I2C0, so I2C0 on any other pin is not available."""
    i2c = (n // 2) % 2
    f = {"spi": f"SPI{(n // 8) % 2} {('RX', 'CSn', 'SCK', 'TX')[n % 4]}",
         "uart": f"UART{((n // 4) + 1) // 2 % 2} {('TX', 'RX', 'CTS', 'RTS')[n % 4]}",
         "i2c": f"I2C{i2c} {('SDA', 'SCL')[n % 2]}" + (" (not available: I2C0 is the phone's bus)" if i2c == 0 and n not in (20, 21) else ""),
         "pwm": f"PWM slice {(n // 2) % 8} channel {'AB'[n % 2]}",
         "pio": True}
    if n >= 26:
        f["adc"] = f"ADC{n - 26}"
    return f


gpio = []
for n in list(range(0, 23)) + [26, 27, 28]:
    name = f"GP{n}"
    pin = next(k for k, v in PICO.items() if v.split("/")[0] == name)
    where = [f"{r} pin {e['pin']}" for r, h in headers.items() for e in h["pins"] if e.get("gpio") == n]
    access = where or [f"only the Pico's own pad {pin} (south row): solder a wire to its outer end"]
    g = {"gpio": n, "pico_pin": int(pin), "pico_pad_mm": pad_at("U1", pin), "header": where, "access": access,
         "kit_use": KIT_USE.get(name), "board_ui": BOARD_UI.get(name), "template_use": TEMPLATE_USE.get(name),
         "functions": functions(n)}
    g["adc"] = int(PICO[pin].split("ADC")[1]) if "ADC" in PICO[pin] else None
    g["module_internal"] = None
    g["free"] = g["kit_use"] is None and g["board_ui"] is None
    gpio.append(g)
for name, use in (("GP23", "SMPS power-save control (on the module)"), ("GP24", "VBUS sense (on the module)"),
                  ("GP25", "LED (on the module)"), ("GP29", "VSYS/3 ADC (on the module)")):
    gpio.append({"gpio": int(name[2:]), "pico_pin": None, "pico_pad_mm": None, "header": [], "access": "on the Pico module only (no pad)",
                 "kit_use": None, "board_ui": None, "template_use": None, "functions": [], "adc": 3 if name == "GP29" else None,
                 "module_internal": use, "free": False})

pogo = [{"pin": int(k), "net": v, "at_mm": pad_at("J10", k)} for k, v in sorted(CONN["J10"].items(), key=lambda kv: int(kv[0]))]
POGO_FN = {"CHG_IN": "phone's charging input (power INTO the phone): to J4, its path and GND return sized for 2 A; check JP2601 limits before feeding it",
           "GND": "ground", "TOH_ID": "ID resistor R20 10k 1% to GND: 8-bit addressed memory, 256-byte blocks",
           "TOH_INT": "interrupt to the phone: low by default (attach detection), high (max 1.8 V) = interrupt, only with the phone's permission. "
                      "R22 2.7k to GND (low, also unpowered); U8 drives it to 1.65 V through R21 2.7k only while GP19 is high",
           "I2C_SCL": "I2C/I3C SCL, 3.3 V, phone is the controller, pull-ups on the phone",
           "I2C_SDA": "I2C/I3C SDA, 3.3 V, phone is the controller, pull-ups on the phone",
           "+5V": "5 V from the phone: as much as the phone allows (1 A today, a software limit; its hardware gives 2 A, which the board carries) (switched by the phone: on while it detects a cover, and afterwards while it keeps the cover powered)"}
for p in pogo:
    p["function"] = POGO_FN[p["net"]]

bb = board.GetBoardEdgesBoundingBox()
info = {
    "schema": "toh-board-info/1",
    "generated_by": "board/generator/gen_boardinfo.py (from design.py and the routed board); do not edit. Paths in it are from the repository root",
    "board": {
        "name": "The Other Half devkit", "working_name": "toh-pico2-dev2", "revision": "PICO-DEV2-2", "board_rev": design.BOARD_REV,
        "description": "The Other Half (TOH) developer board for the Jolla Phone (2026, JP2601): a Raspberry Pi Pico 2 on a "
                       "PCB that screws onto the phone's back, with the phone's TOH interface, ID memory, ESD protection and female headers",
        "phone": "Jolla Phone (2026), JP2601 TOH interface (https://docs.sailfishos.org/Develop/Hardware/JP2601-TOH/)",
        "coordinates": "mm, TOH coordinates: origin at the phone back's top-left corner, x right, y down, seen from the "
                       "back of the phone (the side the board sits on); the board's top side faces away from the phone",
        "outline_mm": [toh(bb.GetOrigin()), toh(bb.GetEnd())],
        "holes": [{"ref": f.GetReference(), "at_mm": toh(f.GetPosition()),
                   "drill_mm": round(pcbnew.ToMM(max(p.GetDrillSize().x for p in f.Pads())), 3),
                   "use": {"MH": "M1.4 screw into the phone's insert", "TH": "JLC tooling hole (no screw)"}[f.GetReference()[:2]]}
                  for f in sorted(board.GetFootprints(), key=lambda f: f.GetReference())
                  if f.GetReference()[:2] in ("MH", "TH") and f.Pads()],
        "thickness_mm": 1.6, "layers": 2,
        "bottom_layer": "GND only on the main board (the phone's battery plate touches it); nothing may be added on the bottom",
        "fixing": "two M1.4 screws, at most 3.6 mm long (the board is 1.6 mm and the inserts 2 mm deep), through MH1 and MH2 into the phone's two "
                  "bottom screw inserts; no cover in the kit (board/mech/ has a 3D-printable cover design to adapt)",
        "height_limit_mm": "none without a cover; under the optional cover's plate (board/mech/): 3.8 mm; "
                           f"the {SOCKETS_1X10[SOCKET_1X10][3]:g} mm sockets stand in windows in the plate (5 mm: flush with its top)",
    },
    "mcu": {
        "module": "Raspberry Pi Pico 2 (RP2350A, 4 MB flash, on-module 3.3 V buck regulator)",
        "fitted": "optional: hand-soldered by its castellated edge, factory-assembled (with-pico kit), or left off "
                  "(then wire any MCU to the Pico footprint's pads 23 GND, 25 INT_DRV, 26 SDA, 27 SCL, and VSYS from J2)",
        "orientation": "USB end at the board's right edge (the receptacle overhangs it); pins 1-20 along its north side, 21-40 south",
        "pins": [{"pin": int(k), "function": v, "net": CONN["U1"].get(k), "at_mm": pad_at("U1", k)} for k, v in PICO.items()],
        "debug_pads": {"SWCLK": "J1 pin 1", "GND": "J1 pin 2", "SWDIO": "J1 pin 3"},
        "flashing": "USB: plug in, hold BOOTSEL, tap reset (SW2), let go of BOOTSEL, copy a .uf2 to the RP2350 drive; or SWD on J1",
        "logic_level": "3.3 V",
    },
    "gpio": gpio,
    "user_interface": {
        "button": {"ref": "SW1", "gpio": 16, "part": "XKB TS-1187A-B-A-B, 5.1 x 5.1 mm SMD tactile switch, 1.5 mm tall (LCSC C318884)",
                   "at_mm": toh(fp("SW1").GetPosition()), "wiring": "GP16 to GND when pressed; no external pull-up",
                   "cover": "with the optional printed cover: a plunger (board/mech/plungers.stl) in a 3.4 mm window in the cover's plate presses it"},
        "led": {"ref": "D2", "gpio": 18, "part": "red 0603 LED KT-0603R (LCSC C2286) with R25 1k",
                "at_mm": toh(fp("D2").GetPosition()), "wiring": "GP18 -> R25 1k -> D2 -> GND: high = on",
                "cover": "with the optional cover: seen through a 2 mm window in its plate"},
        "reset": {"ref": "SW2", "pico_pin": 30, "net": "RUN", "part": "XKB TS-1187A-B-A-B (LCSC C318884), as SW1",
                  "at_mm": toh(fp("SW2").GetPosition()), "wiring": "RUN to GND: restarts the Pico 2",
                  "cover": "through a printed plunger in a 3.4 mm window, like SW1"},
        "bootsel": {"where": "the Pico 2's own BOOTSEL button, on the module", "cover": "a 3.2 mm hole above its plunger "
                    "(which sits under the plate): press it with a pen tip. Hold BOOTSEL and tap reset (SW2) to restart "
                    "into the USB bootloader with the cover on"},
        "pico_led": {"gpio": 25, "note": "on the module (hidden under the optional cover)"},
    },
    "headers": headers,
    "power": {
        "+5V": {"source": "phone, pogo pin 7", "max_current_a": "what the phone allows: 1.0 today", "board_rated_a": 2.0, "present_when": "the phone switches it on (GP28 tells)",
                "where": "pogo pad 7; feeds D1 -> VSYS, U6 (TOH memory and U8, the INT driver), R23 (sense)"},
        "VSYS": {"source": "phone 5 V through D1 (SS34 Schottky, 3 A, ~0.3-0.45 V drop) or the Pico's USB VBUS (diode-OR'd on the module)",
                 "where": "J2 pin 3; Pico pin 39 (both labelled VSYS); U7's input", "note": "the Pico's USB can't feed the phone (D1)"},
        "+3V3": {"source": "U7 TLV62569 buck on the board, from VSYS (also without a Pico; on the phone's 5 V or the Pico's USB)",
                 "where": "J2 pin 1, J3 pin 2 (Qwiic)", "max_current_ma": 1000,
                 "note": "U7 switches up to 2 A, but the phone's 5 V (1 A today by the phone's software, 2 A by its hardware) feeds the Pico too; the board's 3V3 tracks carry about 1 A. "
                         "Not the Pico's 3V3(OUT) (pin 36, unconnected): never tie the two"},
        "3V3_MEM": {"source": "U6 XC6206P332MR from the phone's +5V (present only while the phone supplies 5 V)", "where": "U5 (TOH memory) and C6; R26 (Q1's gate pull-up) and R21 (INT's high level)", "note": "not for other loads"},
        "GND": {"where": "J1 pin 2, J2 pin 2, J3 pin 1 (Qwiic), J4 pin 1, Pico pins 3, 8, 13, 18 (on J5/J6), the whole bottom layer"},
    },
    "phone_interface": {
        "pogo_pins": pogo,
        "i2c": {
            "pico_pins": {"SDA": "GP20 (pin 26)", "SCL": "GP21 (pin 27)", "peripheral": "I2C0"},
            "voltage": 3.3, "phone_clock_hz": 400000, "phone_bus_mode": "I3C controller in mixed-fast mode, talking legacy I2C",
            "pullups": "on the phone; none on the board, add none",
            "clock_stretching": "not honoured by the phone: answer reads within ~2 us (see software/firmware/src/slave.rs)",
            "spike_filter": "set IC_FS_SPKLEN >= 8 on the RP2350 (I3C traffic on the bus)",
            "addresses": [
                {"address": "0x50-0x57", "device": "U5 FT24C16A (24C16 EEPROM, 8 x 256-byte blocks, 16-byte pages)",
                 "use": "the TOH memory: the JTOH descriptor the phone reads at 0x50 when the board is attached"},
                {"address": "0x58", "device": "the Pico 2 (template firmware's I2C target)",
                 "use": "the template's command mailbox; your firmware may move it, off 0x50-0x57"},
            ],
            "phone_registration": "the phone's i2c-dev only reaches addresses listed under `devices:` in the cover's TOH config "
                                  "(/usr/share/tohd-1/tohs/<vendor>/<product>/*.yaml)",
            "header": "J3, Qwiic (1 GND, 2 3V3, 3 SDA, 4 SCL): Qwiic / STEMMA QT boards plug in, with or without the Pico (the phone is the bus controller; register their addresses in the TOH config)",
            "test_pads": {
                "TP1": {"net": "QW_SDA", "label": "SDA", "at_mm": toh(fp("TP1").GetPosition()), "use": "the Qwiic connector's SDA (J3 pin 3), its side of JP5"},
                "TP2": {"net": "QW_SCL", "label": "SCL", "at_mm": toh(fp("TP2").GetPosition()), "use": "the Qwiic connector's SCL (J3 pin 4), its side of JP4"},
                "TP3": {"net": "+3V3", "label": "3V3", "at_mm": toh(fp("TP3").GetPosition()), "use": "the board's 3.3 V (U7), as Qwiic pin 2 and J2: wire your own I2C board"},
                "TP4": {"net": "GND", "label": "GND", "at_mm": toh(fp("TP4").GetPosition()), "use": "GND, beside TP3"},
            },
            "solder_jumpers": {
                "JP1": {"joins": ["I2C_SDA", "GP26"], "at_mm": toh(fp("JP1").GetPosition()), "default": "open"},
                "JP2": {"joins": ["I2C_SCL", "GP27"], "at_mm": toh(fp("JP2").GetPosition()), "default": "open"},
                "JP4": {"joins": ["I2C_SCL", "QW_SCL (J3 pin 4, TP2)"], "at_mm": toh(fp("JP4").GetPosition()), "default": "closed (bridged)"},
                "JP5": {"joins": ["I2C_SDA", "QW_SDA (J3 pin 3, TP1)"], "at_mm": toh(fp("JP5").GetPosition()), "default": "closed (bridged)",
                        "use": "cut both JP4 and JP5 to take the Qwiic connector off the phone's bus, then wire TP1 (SDA) / TP2 (SCL) to a Pico I2C pair: "
                               "for Qwiic devices that need clock stretching (the phone can't), or to keep a breakout's pull-ups off the phone's bus. "
                               "The Pico then needs pull-ups if the breakout has none. Solder across both to put them back"},
                "JP3": {"joins": ["I2C_SDA", "MEM_SDA (U5, the TOH memory)"], "at_mm": toh(fp("JP3").GetPosition()), "default": "closed (bridged)",
                        "use": "cut the copper strip between its pads to take the TOH memory off the phone's bus, e.g. to answer at 0x50 from the Pico. Cut-only: put it back with a short wire across its pads, not a blob of solder (U5's SCL / GND pins are 0.35 mm away)"},
                "use": "close both (a blob of solder across each) to put the phone's SDA / SCL on J7 (pin 3 SDA, pin 2 SCL, pin 1 GND): "
                       "for a microcontroller wired to J7 instead of a Pico, or to give the Pico its second I2C block (I2C1: GP26 SDA, GP27 SCL) on the phone's bus",
                "closed_rules": "GP26 / GP27 are then phone bus lines: open-drain only, internal pull-ups off, no ADC use; the same rules as GP20 / GP21 (docs/WARNINGS.md)",
                "open_stub_mm": "about 14 on SDA, 2 on SCL while open; harmless at 400 kHz",
                "length": "both branches reach their Pico pin (31 / 32) first and J7 hangs off the pin; from the tongue vias through closed jumpers, SDA / SCL measure about 46 / 48 mm to the Pico pins and 57 / 56 mm to J7 (a meander on GP27 splits the 3.3 mm J7 pad offset)",
            },
            "esd": "one ESD5Z5.0 TVS per line on the pogo tongue: D3 INT, D4 SDA, D5 SCL, D6 +5V (about 80 pF each)",
        },
        "int": {
            "pico_pin": "GP19 (pin 25) -> U8 SN74LVC1G126 enable and input (R26 4.7k pull-down)",
            "on_the_pogo_pin": "asserted = high (1.65 V, 1.60-1.70 V: U8's output on U6's 3.3 V through R21 2.7k / R22 2.7k; U6 runs on the phone's 5 V only; spec max 1.8 V); "
                               "released = low (R22 alone)",
            "from_the_pico": "push-pull: GP19 HIGH asserts INT, LOW releases it (firmware feature rev2)",
            "default": "low (the spec's default) in every state the Pico isn't asserting: unpowered (U8's output floats, R22 holds INT low, so the phone sees the attach), "
                       "while the phone's 5 V ramps, and with the Pico absent, unflashed or unpowered (R26 holds U8's enable low)",
            "rev1": "REV 1 had R21 from U6's 3.3 V with Q1 holding INT low: INT rose at every power-up until Q1 caught up (a spurious interrupt)",
            "permission": "JP2601: a TOH raises INT only once the phone allows it. The template asserts INT for a pending event "
                          "only after command 0x06 INT 1 and only while the phone supplies 5 V (GP28); toh-templated sends it",
            "safety": "INT's high level comes only from U8 on U6, which runs on the phone's 5 V: the Pico can't drive an unpowered phone's INT",
        },
        "id": {"resistor": "R20 10k 1%", "spare": "R30: an 0805 footprint in parallel, not fitted, for your own value (lift R20 first)", "meaning": "8-bit addressed memory with 256-byte blocks at 0x50"},
        "charging_input": {"pogo_pin": 1, "header": "J4 (GND, CHG)", "voltage_v": "5-9", "board_rated_a": 2.0, "phone_current": "not known yet (bring-up check)", "pi_flag": "set the descriptor's PI for a cover that feeds it (toh-template-ctl eeprom-image FILE power-input; the package installs toh-template-eeprom-pi.bin)", "warning": "power INTO the phone: never above 9 V, never from the phone's own 5 V (pin 7 / J2)"},
    },
    "software": {
        "template": "software/ (firmware, toh-templated service, Sailfish app, virtual TOH)",
        "firmware": {"path": "software/firmware", "language": "Rust (embassy-rp)", "build": "software/firmware/scripts/build.sh",
                     "identity": {"vendor_id": "0x0000 (JP2601 development vendor ID)", "product_id": "0x0001"},
                     "descriptor": "built on the host (software/host/toh-client/src/image.rs, IDs and names in toh-client/src/lib.rs), installed as "
                                   "/usr/share/toh-templated/toh-template-eeprom.bin and written into U5 on the phone with Symbiosis's toh_writer "
                                   "(package symbiosis-tools); fit the board again afterwards. The firmware never writes U5"},
        "protocol": "software/README.md, 'The protocol'",
        "service": {"name": "toh-templated", "dbus": "org.sailfishos.TohTemplate1 at /org/sailfishos/TohTemplate1 (system bus)",
                    "symbiosis_config": "software/host/packaging/toh/0000/0001/10-template.yaml"},
        "virtual_toh": "cd software/host && cargo build --release -p toh-templated --features virtual-toh && "
                       "./target/release/toh-template-ctl --virtual ../firmware/dist/toh-template.bin demo",
    },
    "docs": {"getting_started": "docs/GETTING_STARTED.md", "by_hand": "docs/BY_HAND.md", "overview": "README.md", "without_pico": "docs/WITHOUT_PICO.md", "board": "docs/HARDWARE.md", "warnings": "docs/WARNINGS.md", "open_issues": "docs/OPEN_ISSUES.md", "software": "software/README.md",
             "cover": "board/mech/README.md", "ordering": "docs/ORDERING.md", "schematic": "board/output/common/toh_pico2_dev2_schematic.pdf"},
}
json.dump(info, open(out, "w"), indent=2)
print(f"board info: {out}")
