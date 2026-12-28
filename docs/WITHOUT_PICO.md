# If you have the kit without a Pico 2

The Other Half (TOH) devkit also comes without a Raspberry Pi Pico 2. That kit has everything else on it: the interface to the Jolla Phone (2026), the TOH memory (U5), the button, the LED, the sockets, the Qwiic connector and the 3.3 V regulator. The Pico's pads come tinned. There are four ways to continue:

1. **Solder on a Pico 2**, and from then on it's the same kit as the one with the Pico. It's the quickest way to the template.
2. **Wire in a microcontroller of your own** (an ESP32, an STM32, an nRF, …) in the Pico's place.
3. **No microcontroller at all:** the phone talks directly to Qwiic sensors on J3.
4. **A charging-only cover:** a Qi receiver or a battery pack feeding the phone's charging input, with no microcontroller and no software.

Whichever you pick, the phone identifies the board by its TOH memory. You write that memory the same way every time, with `toh_writer` from the phone (section 5 below). It doesn't depend on the microcontroller.

The virtual cover is an emulator that runs the Pico 2 firmware ([BY_HAND.md](BY_HAND.md), "2. Before the kit: the virtual cover"). So it's useful for way 1, and for learning the protocol whichever way you go.

## 1. Solder on a Pico 2

You need:
- a Raspberry Pi Pico 2 (RP2350, without headers)
- a soldering iron with a fine tip, and flux
- two M2 screws (or pins, or drill bits) to hold the module while you tack it.

1. Read [HARDWARE.md](HARDWARE.md), "Soldering the Pico (kit without a Pico)". The footprint has long pads, alignment holes and a soldering zone kept clear for you.
2. Lay the Pico on its footprint with its USB end at the board's east edge, seen from the back of the phone. The silkscreen line under the module marks its west end, and "PICO 2" runs along it. Push the M2 screws through two opposite corner holes: through the Pico's own mounting holes into the board's alignment holes.
3. Tin one corner pad, tack the module there and check that it's square. Tack the opposite corner, then solder the rest with flux. When you solder pin 38, mind R23 / R24 just south of pins 37 / 38.
4. Take the screws out. The module must sit flat on the board, with nothing under it.

Then continue with [BY_HAND.md](BY_HAND.md), "Flash the Pico". Everything from there is the same as for the kit with the Pico fitted.

A Pico 2 W fits too, but the template drives GP25, which is the W's radio line. Take that out of the firmware first ([HARDWARE.md](HARDWARE.md), "The Pico 2"). A Pico 1 also fits the footprint, but the template firmware is for the RP2350.

## 2. Your own microcontroller

Wire it to the Pico footprint's pads. They are labelled on the board ([HARDWARE.md](HARDWARE.md), "Your own microcontroller instead of the Pico").

- **SDA and SCL:** pad 26 (GP20) and pad 27 (GP21), the phone's I²C bus. Or close the solder jumpers JP1 / JP2 and use J7: pin 3 SDA, pin 2 SCL, pin 1 GND. Use 3.3 V logic and **no pull-ups**: the phone has them.
- **GND:** pad 23, or any GND pin on the sockets.
- **Power:** from J2. Use **3V3** (the board's regulator, up to about 1 A) or **VSYS** (the phone's 5 V after a diode, about 4.7 V). Both are on only while the phone supplies 5 V.
- **INT** (optional): pad 25 (GP19). It drives INT through the buffer U8: drive it **high** to raise the phone's INT, and low otherwise (R26 holds it low). Raise INT only after the phone has allowed it, and only as a short pulse. On a REV 1 board it's the other way round, through the transistor Q1: pull it low to raise INT, make it an input otherwise, and never drive it high.

Your firmware is an **I²C target** on the phone's bus: it answers, and the phone starts every transfer. The rules are below, and [WARNINGS.md](WARNINGS.md) has the reasons.
- Use a target address of your own. Keep off 0x50–0x57 (the TOH memory), and off 0x58 (the template) if you might also fit a Pico with the template.
- Answer reads within microseconds. The phone doesn't wait for clock stretching.
- Never become an I²C controller on this bus, and never switch on pull-ups.
- Your board may be able to run from its own USB while the phone's 5 V is off. If so, nothing it does may push current into the phone's lines.

On the phone side you have two choices:
- **Speak the template's protocol.** It's described in [software/README.md](../software/README.md), "The protocol": a mailbox at one address, commands with an id, a status block and one event slot. Then the template's service, `toh-client` and app work with your microcontroller as they are. If your address isn't 0x58, change it in `software/host/toh-client/src/lib.rs` (`TOH_ADDRESS`).
- **Your own protocol.** Then write your own service on top of `toh-client`'s `Bus`. It gives you plain I²C transfers to any registered address (`Bus::transfer`).

Either way, list your address under `devices:` in the TOH config, `software/host/packaging/toh/<vendor>/<product>/10-template.yaml`. The phone only reaches registered addresses.

## 3. No microcontroller: Qwiic sensors read by the phone

J3 is a Qwiic connector on the phone's own I²C bus, powered from the board's 3.3 V. With nothing in the Pico's place, the phone's service can read Qwiic / STEMMA QT sensors directly:

1. Plug the sensor into J3. If it has its own pull-ups, read [WARNINGS.md](WARNINGS.md) first. With nothing on the board's USB, the board is only powered while the phone supplies 5 V, which is the safe case.
2. List the sensor's address under `devices:` in the TOH config, in place of the template's 0x58.
3. Read it from the service through the borrowed bus, as in [BY_HAND.md](BY_HAND.md), "Or: a Qwiic sensor read by the phone". The template service also polls the template firmware at 0x58 for events (`watch_events` in `software/host/toh-templated/src/main.rs`). Without a Pico, take that out.

## 4. A charging-only cover

Here a Qi receiver, or a battery pack with its own charger and 5 V boost, feeds the phone through J4. J4 is pogo pin 1, the phone's charging input ([HARDWARE.md](HARDWARE.md), "The phone interface").

1. Connect its output to J4: CHG and GND. Solder the wires flat on the pads and lead them away from the pogo pads.
2. Keep it to **5–9 V**. Many "10 W / 15 W" Qi receivers and USB-PD trigger boards put out 9–12 V or more, which is too much.
3. Write the descriptor with the `PI` flag ("power input"). It tells the phone that the cover feeds it. The service package installs this image, and you write it with `devel-su toh_writer /usr/share/toh-templated/toh-template-eeprom-pi.bin`. Or build your own with `toh-template-ctl eeprom-image FILE power-input`.
4. A battery cover charges its own cell from its own USB port, never from the phone's 5 V (pogo pin 7), or from J2, whose VSYS (about 4.7 V, the phone's 5 V after a diode) and 3V3 come from it. Feeding pin 1 from the phone's own 5 V is a loop.

JP2601 limits pin 1 to 5–9 V and at most 1 A. Three things are still to be seen on the board, as part of the bring-up checks ([OPEN_ISSUES.md](OPEN_ISSUES.md), "Bring-up checks"):
- whether the phone needs `PI` before it takes power from pin 1
- how much current it actually takes, within that 1 A
- whether such a cover needs a TOH config on the phone.

## 5. Write the TOH memory

The board's TOH memory (U5) comes blank, whichever way you went.

1. Set your cover's IDs and names in `software/host/toh-client/src/lib.rs`, or keep the template's while you develop.
2. Follow [BY_HAND.md](BY_HAND.md), "Install the service and the app", "Fit the board" and "First attach". The package installs the descriptor image, and `toh_writer` writes it from the phone.

To build an image yourself, use `toh-template-ctl eeprom-image FILE`, or Symbiosis's `create_toh_bin` from a YAML description.

Don't program U5 with an EEPROM programmer on the board. U5 is powered only from the phone's 5 V, through U6, and a programmer's own supply could feed U6's output backwards.

## Gotchas

Things that cause trouble without a Pico on the board:

- **Off the phone, the board has no power.** With no Pico there's no USB on the board, so its 3V3 and VSYS only exist while the phone supplies 5 V. To work on your microcontroller at your desk, power it from its own USB, and then mind the next point.
- **Your microcontroller on its own USB, on a phone that's off:** nothing on SDA, SCL or INT may then be driven or pulled high. That includes internal pull-ups. Many Arduino-style I²C libraries switch them on by default, so switch them off.
- **3.3 V logic only.** The phone's bus is 3.3 V. A 5 V board, such as an Arduino Uno, must not go on SDA, SCL or INT.
- **VSYS is about 4.7 V, not 5 V.** A 5 V board's regulator may not like it. For a 3.3 V microcontroller, take 3V3 from J2.
- **Answer in microseconds.** The phone doesn't wait for clock stretching. Many I²C target libraries hold the clock while your code prepares the reply, or answer from a slow callback. The phone then reads garbage. Have the reply in the hardware's buffer before the read comes, as the template's `slave.rs` does.
- **The phone's bus runs in I3C mixed mode:** it can also run the faster I3C protocol, and plain I²C devices work on it. They are fine as long as their 50 ns input spike filter is on. That's usual, but check it if you configure the I²C block by hand.
- **Addresses 0x50–0x57 (the TOH memory) are all taken.** U5 answers on all eight, not just 0x50. And 0x58 (the template) is taken too, if you might solder on a Pico with the template later.
- **Some Pico pads are wired to parts on the board.** Use them for those parts, or not at all:
  - pad 21 (GP16) goes to the button SW1
  - pad 24 (GP18) goes to the LED D2 through 1 kΩ
  - pad 34 (GP28) goes to a 4.7k / 4.7k divider from the phone's 5 V, which sits at about 2.5 V while the phone supplies 5 V.
- **INT is active-high on REV 2.** Pad 25 (GP19) sits low through R26; driving it high raises INT through U8. On REV 1 it sits at 3.3 V through R26 from the TOH memory's supply: pull it low or let it go there, since driving it high feeds that supply.
- **JP1 / JP2 closed** put the phone's bus on pads 31 / 32 (GP26 / GP27) and on J7 as well. The same rules apply there.
- **The phone only reads U5 at attach or start-up.** After `toh_writer`, shut the phone down and switch it on again, or remove the board and attach it again. When you write U5 again later, stop your service first: it holds the bus while it runs.
- **The phone only reaches addresses in your TOH config** (`devices:`). A new address that isn't listed gives "No such file or directory".
- **The virtual cover runs the Pico 2 firmware.** It's no help for another microcontroller's code, though the protocol and the phone side behave the same.
