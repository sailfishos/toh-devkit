# The Other Half devkit: notes for AI coding agents

This is The Other Half (TOH) devkit for the Jolla Phone (2026): a Raspberry Pi Pico 2 on a board that screws onto the phone's back, with the phone's TOH interface. People use it to build covers: wiring parts to the headers, writing Pico 2 firmware, and writing the Sailfish service and app that talk to it.

## Read first

- **`board/board.json`**: the board in machine-readable form. It covers:
  - every header pin with its net, GPIO and position;
  - which GPIOs are free and which the kit uses;
  - power rails and limits;
  - the phone's I2C bus (addresses in use, speed, pull-ups), INT polarity and the pogo pins;
  - where the software lives.

  It's generated from the board's sources (by `board/generator/gen_boardinfo.py`): trust it over prose, and don't edit it (see "Changing the board"). Coordinates are TOH coordinates in mm (`board.coordinates`).
- **`docs/WARNINGS.md`**: what can feed power into the phone or break the TOH protocol. Check firmware and wiring against it.
- **`docs/GETTING_STARTED.md`**: the journey users follow with you, in three stages (get set up; prototype on a breadboard; make it a board). `docs/BY_HAND.md` has every command of the same journey; `docs/WITHOUT_PICO.md` is for a board without a Pico 2; `docs/ORDERING.md` for ordering boards (the user's step).
- `docs/HARDWARE.md`: the board; `software/README.md`: the template's protocol, the TOH memory, build and test; `docs/OPEN_ISSUES.md`: what's being checked during bring-up, and known limits. Where a user relies on hardware behaviour, say whether it comes from the emulator, the design or a measurement.

## Working with the user

Users usually follow `docs/GETTING_STARTED.md`: they describe what they want, and you do the building, coding and testing. They do the physical steps and anything that needs root on their phone.

- **Build and test yourself:** `software/firmware/scripts/build.sh`, then the virtual cover's `demo` (see "Workflows"), and show the result. For something interactive, give the user the `… shell` command to run in their own terminal (below).
- **Root on the phone is the user's.** Don't ask for their phone's root password. Give them the `devel-su …` commands to run, and read back what they paste. Copying files over SSH as `defaultuser` is fine with their OK; it needs an SSH key on the phone (`ssh-copy-id defaultuser@<phone>`, which the user runs once), since the SSH password is the same as the root one.
- **Physical steps are the user's:** pressing BOOTSEL and RESET, wiring, soldering, fitting the board. Tell them exactly which pin, by the label printed next to it on the board, and what to look for afterwards.
- **Before wiring anything new,** say which docs/WARNINGS.md rules apply. If you change the pin or I²C set-up in `software/firmware/src/main.rs`, explain the change against docs/WARNINGS.md.
- **A new I²C address** goes under `devices:` in the TOH config (`10-template.yaml`) and stays off 0x50–0x58. The release config lists only 0x58; the development package's `20-development.yaml` adds the development binary's bus access and 0x50 (Symbiosis adds the files' lists together). The service's generic D-Bus `Command` method exists only in development builds (`virtual-toh`): give each new command its own D-Bus method. software/README.md, "Before you ship", is the security checklist for a cover others install.
- **`toh_writer` only onto this template's board.** It overwrites a cover's TOH memory. If Symbiosis or the service reports another cover's IDs (e.g. `the attached TOH is ffff:0001, not this service's`), a different cover is attached: say so, and never suggest `toh_writer` for it. Suggest it only for the user's own devkit board, when its memory is blank or holds an older image of this template.
- **Say where a claim comes from:** the virtual cover, the design (`board/board.json`, the schematic) or a measurement on the board. The virtual cover models the template's board, plus a simulated TMP102 on I²C1 for the sensor example (`software/README.md`, "What the virtual cover simulates"); nothing else you add.
- **Parts: check the datasheet.** Pins, I²C addresses, address pins, default resolution and supply range differ between similar parts (a TMP105 has one address pin, a TMP102 one, a TMP75 three). Name the datasheet you used, and say when you're going from memory.
- **Suggesting parts:** 3.3 V logic, within the power budget (`board/board.json` `power`; the phone gives 1 A at 5 V for everything), easy to get as breakout boards with 2.54 mm pins or Qwiic. A part the Pico reads goes on its own buses (J5 / J6: I²C1, SPI, UART), never on J3: J3 is the phone's bus, where only the phone's service can read it. A Qwiic breakout for the Pico needs a Qwiic-to-jumper cable to the GP2 / GP3 sockets. **Give the wiring plan by the labels printed on the board**: each socket pin is marked with its name, which is the pin's `net` in `board/board.json` `headers` (`GP2`, `3V3`, `GND`, `VSYS`, `GP26`…; the `+3V3` net is printed `3V3`). J numbers and socket pin numbers aren't printed, so add them in brackets at most. The board also prints `SDA` / `SCL` south of the Pico, next to `INT`: those are the phone's bus, never for the user's parts; say so when you wire an I²C part. Say which bus each part is on: the Pico's own (I²C1, SPI, UART) or the phone's (J3, and J7 with JP1 / JP2 closed).
- **Before an on-board part takes header GPIOs** (and `KIT_USE` takes them off the free list), ask the user: those pins are theirs for prototyping. `board/board.json`'s `gpio[].functions` lists what each pin can do (SPI, UART, I²C1, PWM, ADC; I²C0 is the phone's bus).
- **Changing the PCB:** edit `board/generator/design.py` and `gen_pcb.py` and run `board/generator/build.sh`, then report ERC, DRC and what moved. Never order boards or submit files to a manufacturer: the user reviews and orders.
- **New commands:** the template uses `01`–`06`; docs/BY_HAND.md's examples take `07` (the press counter) and `08` (the sensor). Give a command of your own the next number free in this firmware, not a fixed one, and keep `PROTOCOL_VERSION` (it's the transport, not your command set).
- **Show new hardware in the virtual cover too:** add the part to `software/host/toh-virtual/src/lib.rs` (a GPIO the way the button and LED are, an I²C part the way the TMP102 is: software/README, "What the virtual cover simulates"), show it in `toh-template-ctl`'s shell and add `demo` checks, or the demo only checks the command bytes. Say so when you couldn't.
- **Your shell may not have the user's PATH.** If `cargo` isn't found, look in `~/.cargo/bin` (on Ubuntu, `~/.bashrc` adds it only for interactive shells) and add it to PATH before installing anything. Install nothing without asking.
- **One toolchain.** The firmware pins its Rust in `software/firmware/rust-toolchain.toml`; the first build downloads it (a few hundred MB). Don't override it (`RUSTUP_TOOLCHAIN`, `+stable`) to get past a problem: the image you test must be the one that's packaged. If you can't build with the pinned one, stop and tell the user.
- **Keep scratch files inside the repository** (e.g. under `target/`), not in `/tmp`, and clean up processes you start (by PID, never a broad `pkill`).
- **The service can be tested on the desktop:** on a session bus, as software/README describes (`toh-templated --session --virtual`, then `gdbus call`); needs dbus-daemon and gdbus (dbus and glib).
- **Change all four layers together** when a command changes: firmware (`commands.rs`), `toh-client`, the service's D-Bus method, the app. `docs/BY_HAND.md` has worked examples to follow: "a button-press counter" (all four layers, no new hardware) and "a sensor on the Pico's own I²C" (a TMP102 on I²C1, with its °C conversion and interrupt priority).

## Facts that are easy to get wrong

- **INT goes through U8 on REV 2 boards (the production board, "REV 2" on the back).** Drive GP19 **high** to assert INT and **low** to release it; R26 holds it low before the firmware runs. U8 runs on U6, the TOH memory's 3.3 V regulator, which only runs on the phone's 5 V, so INT can't rise while the phone's 5 V is off. The default firmware build is for REV 2. The first test boards (REV 1) were inverted through Q1: there GP19 is open-drain, low asserts INT, and it must never be driven high (it would back-feed the phone); build with `BOARD_REV=1`. Keep GP28 (the 5 V sense, through R23) an input on both.
- **Don't enable the RP2350's pull-ups on GP20/GP21** (embassy's I2C configs default to them on): with the phone's 5 V off they'd feed the phone's bus, and through U5's protection diodes the phone's 5 V pin.
- **INT needs the phone's permission.** The JP2601 spec keeps INT low by default; a TOH may raise it only once the phone allows it. The template asserts INT only after the phone sends command `0x06` INT 1 (toh-templated does) and only while the phone supplies 5 V.
- **0x50–0x57 is U5, the TOH memory (an EEPROM).** Keep your firmware's I2C target elsewhere (the template uses 0x58).
  - The phone reads the cover's JTOH descriptor from U5 at attach and at start-up. To make it read a new one, the user shuts the phone down and switches it on again.
  - The firmware never writes U5. The descriptor is built on the host (`software/host/toh-client/src/image.rs`, from the IDs and names in `toh-client/src/lib.rs`), installed as `/usr/share/toh-templated/toh-template-eeprom.bin`, and written once on the phone with Symbiosis's `toh_writer` (package `symbiosis-tools`); the user then restarts the phone. Never make the firmware an I2C controller on the phone's bus.
- **The phone's bus doesn't wait for clock stretching.** An I2C target on the Pico must answer reads within microseconds. Keep `software/firmware/src/slave.rs`'s interrupt-in-RAM design, at the top interrupt priority. **Every interrupt you add** (another I²C, SPI, PIO, DMA, a timer) gets a lower one: `interrupt::<NAME>_IRQ.set_priority(Priority::P3)`, as `main.rs` does for TIMER0 and USB. Embassy leaves new ones at the top priority, level with the phone's handler.
- **No pull-ups on the phone's bus** (the phone has them). The phone runs it at 400 kHz, 3.3 V.
- **The phone only reaches registered addresses.** Every address the phone-side service talks to must be listed under `devices:` in the TOH config, `software/host/packaging/toh/<vendor>/<product>/*.yaml`.
- **The board's own button, light and reset:** SW1 on GP16 (to GND, pull-up, pressed = low), D2 on GP18 (through R25, high = on), SW2 on RUN (reset). They're south of the Pico, and listed under `user_interface` in `board/board.json`. To flash, hold BOOTSEL (on the Pico) and tap reset (SW2). SWD is on J1, Raspberry Pi's 3-pin JST debug connector (1 SWCLK, 2 GND, 3 SWDIO): a Debug Probe plugs straight in. J3 is a Qwiic connector on the phone's bus (1 GND, 2 3V3, 3 SDA, 4 SCL).
- **J4, the phone's charging input:** pogo pin 1, power INTO the phone: 5–9 V, at most 1 A (JP2601; not more: 12 V Qi receivers and USB-PD triggers are too high), and only while no USB charger is connected to the phone; the board's path is sized for 2 A. A cover that feeds it says so with the descriptor's PI flag (toh-template-ctl eeprom-image FILE power-input, or the package's toh-template-eeprom-pi.bin). Charging the cover's own battery from the phone's 5 V (pogo pin 7; the socket marked `VSYS`, J2) while feeding pin 1 is a loop: never.
- **Power:**
  - The phone's 5 V: the board's 5 V / GND / CHG paths carry 2 A (the phone's hardware maximum); the usable current is whatever the phone's software allows, 1 A today. Only present while the phone switches it on (GP28 reads about 2.5 V then).
  - J2's 3V3 comes from the board's own buck (U7, from VSYS), also without a Pico: up to about 1 A at 3.3 V. Everything on the board shares the phone's 5 V, which gives 1 A today (about 5 W): enough for 1 A at 3.3 V from J2 plus the Pico, with about 0.2 A left on VSYS. It is not the Pico's 3V3(OUT) (pin 36, unconnected): never tie the two.
  - VSYS on J2 is the phone's 5 V after D1, or USB's.
- **Free GPIOs:**
  - On J5/J6 (the Pico's north row): GP0–GP15.
  - On J7, a 1x3 socket south of the Pico: GP26 (ADC0), GP27 (ADC1) and GND, west to east. (Socket pin numbers run the other way: pin 1 is GND.) For high-impedance analogue sources, disable the pad's digital input (RP2350 erratum E9 on early silicon).
  - Solder jumpers JP1 (SDA to GP26) and JP2 (SCL to GP27) come open. Closed, J7 carries the phone's I2C (pin 3 SDA, pin 2 SCL, pin 1 GND), and GP26 / GP27 are the Pico's I2C1 on the phone's bus: treat them like GP20 / GP21 (open-drain, no pull-ups, no ADC). `board/board.json` (`phone_interface.i2c.solder_jumpers`) only gives the factory state (open): ask the user whether they've closed JP1 / JP2 before using GP26 / GP27 as anything else.
  - Three more solder jumpers come bridged: JP4 / JP5 put J3 (Qwiic) on the phone's bus, and JP3 puts U5 (the TOH memory) on it. If the user wants the Pico to drive Qwiic boards (clock stretching, or pull-ups that must stay off the phone's bus), they cut JP4 / JP5 and wire TP1 (SDA) / TP2 (SCL) to a Pico I2C1 pair; the Pico then needs pull-ups. Ask which jumpers they've cut before you assume J3 is on the phone's bus (`phone_interface.i2c.solder_jumpers` gives the factory state).
  - On the Pico's own south pads only: GP17 (pin 22), GP22 (pin 29).
  - Used by the kit: GP19 (INT), GP20/GP21 (the phone's I2C) and GP28 (phone 5 V sense), never for anything else; GP16 (button SW1) and GP18 (LED D2), reusable only if the user gives up the button or LED (ask).
- **Never put copper on the board's bottom layer except GND:** the phone's battery plate touches it.

## Workflows

**Firmware (Rust, embassy-rp).** Build it first: the emulator and the packages use its output.

```sh
software/firmware/scripts/build.sh
```

This writes `software/firmware/dist/toh-template.uf2` for the Pico and `software/firmware/dist/toh-template.bin` for the emulator. To flash the Pico: plug it in over USB, hold BOOTSEL, tap reset (SW2), let go of BOOTSEL, and copy the .uf2 onto the `RP2350` drive.

**Test without hardware** (the same firmware image in an RP2350 emulator, with the board's EEPROM, button, LED, INT and 5 V sense):

```sh
cd software/host && cargo build --release -p toh-templated --features virtual-toh
./target/release/toh-template-ctl --virtual ../firmware/dist/toh-template.bin demo
```

Run `demo` after any firmware change. Add checks to it (`toh-templated/src/bin/toh-template-ctl.rs`) for new commands.

**Make the template your own:**
1. Replace the commands in `software/firmware/src/commands.rs`.
2. Mirror them in `software/host/toh-client` and the service's D-Bus methods (`software/host/toh-templated`).
3. Build the app in `software/app`.
4. Before the cover goes to anyone else, follow the renaming checklist in `software/README.md` ("Making it your own cover"): the IDs and names in `software/host/toh-client/src/lib.rs` (then write the new image into U5 with `toh_writer`), the spec's `toh_vendor` / `toh_product`, the TOH config directory, the D-Bus name and the app's names. `cargo test` in `software/host` checks that the IDs agree; the service rejects a cover whose IDs don't match `toh-client`'s.

**Phone deployment** (the user runs everything with `devel-su`; you build, copy and tell them what to run). After a change that reaches the phone, rebuild and copy the packages without waiting to be asked, and give the reinstall commands:

```sh
software/scripts/package.sh            # needs Docker running; writes software/dist/rpm/
scp software/dist/rpm/*.rpm defaultuser@<phone>:
# the user, on the phone, first time (the virtual package is what stage 1's virtual cover needs;
# development phones only: it lets any app swap the cover):
devel-su pkcon install-local ~/toh-templated-0*.rpm ~/toh-templated-virtual-*.rpm ~/harbour-toh-template-*.rpm
# the user, on the phone, after a rebuild (same version, so replace all three and restart):
devel-su rpm -Uvh --replacepkgs ~/toh-templated-0*.rpm ~/toh-templated-virtual-*.rpm ~/harbour-toh-template-*.rpm
devel-su systemctl restart toh-templated
```

Then tell the user what to do in the app: open **TOH template**; without a board, pull down and choose **Use a virtual cover**, then press the virtual button (or use what you added) and look for the result. If the app was open, close and reopen it after a reinstall.

Check the service talks to the board (any user may call it, so you can run it yourself over SSH): `dbus-send --system --print-reply --dest=org.sailfishos.TohTemplate1 /org/sailfishos/TohTemplate1 org.sailfishos.TohTemplate1.Info`. To use `toh-template-ctl` on the phone, `devel-su systemctl stop toh-templated` first (it holds the bus). The Pico logs over USB serial (`/dev/ttyACM0` on Linux, `/dev/cu.usbmodem*` on macOS): `toh-template-fw …` at start, then an "alive" line every 10 s. A firmware change reaches the phone's virtual cover through the rebuilt `toh-templated-virtual` package (it carries the firmware image), or by copying `software/firmware/dist/toh-template.bin` over `/usr/share/toh-templated/toh-template.bin` (`devel-su`) and switching the app's virtual cover off and on. The interactive virtual cover is for the user to run in their own terminal: `cd software/host && cargo run --release -p toh-templated --features virtual-toh --bin toh-template-ctl -- --virtual ../firmware/dist/toh-template.bin shell`.

**Changing the board:** a new part needs entries in `design.py` (`PARTS`, `CONN`, `LCSC`), `gen_sch.py` (`PLACE`), `gen_pcb.py` (`POS`) and, for a GPIO, `gen_boardinfo.py` (`KIT_USE`): docs/HARDWARE.md, "Changing the board". `build.sh place` overwrites the routed board with an unrouted one. Everything is generated by `board/generator/build.sh`, from `board/generator/design.py` (parts, nets) and `gen_pcb.py` (layout). A full build lays the whole board out again and overwrites the KiCad files and `board/board.json`: the hand-laid tracks (`gen_pcb.py`, including the final touch-up's corner cuts `HAND_CH`) come out as on the production board, the router's may differ once parts change, and `touchup.py` tidies those. So before running it: ask the user whether they've edited the KiCad files by hand (then don't: edit in KiCad instead), make sure their work is committed, and check the tools are there (KiCad 10, Java 25, `FREEROUTING_JAR`; docs/HARDWARE.md, "Changing the board"). For a small change on a board they've already checked, suggest editing in KiCad. Report ERC, DRC and what moved.
