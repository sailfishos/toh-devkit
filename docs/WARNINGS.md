# Warnings

The Other Half (TOH) is an add-on for the back of the Jolla Phone (2026), connected through the phone's pogo pins. This page lists the things that can harm the phone, the board or the TOH protocol, each of them easy to do by accident. The template firmware for the Raspberry Pi Pico 2 already follows the firmware rules, so keep its behaviour when you write your own. The wiring rules are up to you.

## The short version

**Two cases:**
- **You only change what the cover does.** That means the commands in `software/firmware/src/commands.rs`, and the service and app above them. If you leave the pin and I²C set-up in `software/firmware/src/main.rs` alone, you're safe: the template already follows every firmware rule below.
- **You add a part of your own.** Then you do touch `main.rs`. [BY_HAND.md](BY_HAND.md), "Worked example: a sensor on the Pico's own I²C", shows how. Keep off the phone's pins:
  - GP19 (INT)
  - GP20 / GP21 (the phone's I²C)
  - GP28 (the 5 V sense)

  GP16 and GP18 are the board's button and LED. Reuse them only if you give those up. Give any interrupt you add a lower priority than the phone's I²C handler.

Read on when you wire something to the board or write pin code of your own. In plain words, the rules are:
- **When the phone has switched its 5 V off, the board must not send any current into the phone.** The Pico can run from your computer's USB while the phone's side is off. Then nothing the Pico does may push current into the phone. This is called back-feeding, and the GP19, GP28 and pull-up rules below are about it.
- **Never add pull-up resistors of your own to the phone's I²C bus.** A pull-up holds a line high. The phone's bus reaches the sockets J3 and, with JP1 / JP2 closed, J7. The phone has its own pull-ups. Exception: a Qwiic board's own pull-ups are allowed, but only while the phone supplies 5 V. Otherwise cut them.
- **The Pico only answers on the phone's bus. It never starts a conversation there.** In I²C terms, the Pico is a target and never a controller.
- **Nothing with its own power into the Pico's pins.** That means J4's CHG line, a battery, a battery-powered gauge or module, or a Qi receiver. Wired to a GPIO, any of them can power an unpowered Pico through its input. From there it reaches the Pico's 3.3 V and anything on the phone's bus. Better not to wire J4 to a GPIO at all. If you must measure it, use a high-value divider: 100 kΩ or more, scaled to 3.3 V at J4's highest voltage. Then what reaches an unpowered Pico stays negligible.
- **J4 powers the phone, 5–9 V only.** 12 V Qi receivers and USB-PD triggers are too high; the table below has the details. Nothing else on the board may feed the phone.
- **The cover raises INT only after the phone has allowed it**, and never above 1.8 V. INT is the cover's interrupt line to the phone. The template handles this rule.

The details, and why:

## Don't feed the phone while its 5 V is off

The phone supplies the cover with 5 V on pogo pin 7, and switches it on and off. The Pico can run from USB while that 5 V is off: before the phone switches it on, after it switches it off, or with the phone powered down. Nothing on the board may then push current into the phone's pins.

| Don't | Why | Instead |
|---|---|---|
| **Hold GP19 high, or raise it without the phone's permission** | On REV 2 boards GP19 high raises INT, through U8. A held INT looks to the phone like the cover being taken off, and JP2601 lets a TOH raise INT only once the phone allows it. | Drive GP19 high only for a short pulse, after the phone has allowed INT (command `06`), and low otherwise ([HARDWARE.md](HARDWARE.md), "INT, in one paragraph"). |
| **On a REV 1 board: drive GP19 high at all** | On the first test boards (REV 1), GP19 is the gate of Q1, and R26 (10k) connects it to U6's output, the TOH memory's 3.3 V supply. With the phone's 5 V off, driving GP19 high powers U5 and back-feeds U6, and through U6 the phone's 5 V pin. | Treat GP19 as open-drain there: pull it low to raise INT, make it an input to release it. Build the firmware with `BOARD_REV=1`. |
| **Make GP28 an output** | GP28 senses the phone's 5 V through R23 (4.7k from pin 7; 10k on REV 1). Driven high, it feeds pin 7 the same way. | Keep GP28 an input, with no pulls. |
| **Turn on the RP2350's pull-ups on GP20/GP21** (I²C) | **embassy's I²C configs turn them on by default.** embassy is the Rust framework the firmware uses. These pull-ups would pull the phone's bus up while the phone is off. Through U5's protection diodes they can also power the memory chip's supply, and from there pin 7. | Set `sda_pullup = false` and `scl_pullup = false`, as `software/firmware/src/main.rs` does. The phone has its own pull-ups. |
| **Use GP26 / GP27 as ADC or push-pull pins with JP1 / JP2 closed** | When closed, the solder jumpers join GP26 / GP27 and J7's pins 3 / 2 to the phone's SDA / SCL. Driven high or pulled up, those pins back-feed the phone's bus like GP20 / GP21. | Leave JP1 / JP2 open unless you want the phone's I²C on J7. If you close them, use GP26 / GP27 as open-drain only, with pull-ups off. The rules above and below then apply to GP26 / GP27 too. |
| **Make the Pico an I²C controller on the phone's bus** | With the phone's 5 V off, a controller powers the phone's bus and U5 the same way. With the 5 V on, it fights the phone's own controller. | Stay a target. The template never drives the bus. The TOH memory is written from the phone with `toh_writer`. |
| **A Qwiic board on J3 with the phone's 5 V off** | J3 (Qwiic) is on the phone's bus. Its 3V3 comes from U7, which also runs on the Pico's USB alone. Most Qwiic boards carry their own SDA / SCL pull-ups. So with the board on a phone whose 5 V is off and the Pico on USB, they push current into the phone's bus pins. | Use Qwiic boards while the phone supplies 5 V, or cut their pull-up jumpers. The phone has its own pull-ups. Don't add pull-ups or another supply to the bus. Keep Qwiic boards off addresses 0x50–0x57 (the TOH memory) and 0x58 (the template). |
| **Connect a supply to J4 casually** | J4 is pogo pin 1, the phone's **charging input**. Anything on it powers the phone. | Keep to 5–9 V and at most 1 A into the phone (the JP2601 spec). Feed it only while no USB charger is connected: while one is, the phone turns charging from the TOH off. The board's path to J4 is sized with margin (2 A). Never feed it from the phone's own 5 V, or from J2's VSYS (about 4.7 V, the phone's 5 V after a diode) or 3V3, which come from it: the phone would be charging itself in a loop. For a charging cover, set the descriptor's `PI` flag ([HARDWARE.md](HARDWARE.md), "The phone interface"). |

## The phone's INT line

INT (pogo pin 4) is how the cover signals the phone.

- **INT is low by default.** The phone uses it to detect that a TOH is attached. A TOH may raise it (max 1.8 V) **only after the phone has allowed it** (JP2601).
  - The template raises INT only after the phone sends command `06` INT 1. It also needs an event pending and the phone supplying 5 V.
  - **Pulse INT, never hold it.** The phone also uses INT to see the TOH go: a held-high INT looks like the TOH being removed. The template pulses it for 1 ms, once per event.
- **Never connect INT or ID (pogo pins 4 and 3) to 3.3 V or 5 V** (JP2601). The board sets INT's high level with R21/R22 from U6's 3.3 V. U6 only runs on the phone's 5 V. Don't add anything to that net.

## The phone's I2C bus

- **0x50–0x57 belongs to U5**, the TOH memory. Keep your own target address elsewhere. The template uses 0x58.
- **Answer reads within microseconds.** The phone doesn't wait for clock stretching, where a target holds the clock until its reply is ready. Keep `slave.rs`'s design, with the interrupt handler in RAM.
- **The phone only reaches addresses registered** under `devices:` in the cover's TOH config.
- **The TOH memory is written from the phone,** with Symbiosis's `toh_writer`, never by the firmware, and never with an EEPROM programmer on the board: U5 is powered only from the phone's 5 V, through U6, and a programmer's own supply could feed U6's output backwards. After you change the cover's IDs or names, write the new image, then shut the phone down and switch it on again (or remove the board and attach it again).

## Power

- **The phone's 5 V:** at most 1 A (JP2601), and only while the phone switches it on. The board's paths are sized with margin, for 2 A.
- **3V3 on J2:** comes from the board's own buck regulator (U7, fed from VSYS), up to about 1 A. But the phone's 5 V (1 A) feeds the Pico as well. Never tie J2's 3V3 to the Pico's own 3V3(OUT) (pin 36, which is left unconnected).
- **VSYS on J2:** about 4.7 V: the phone's 5 V after the diode D1, or USB's. Don't feed power into it.

## The board

- **No copper except GND on the main board's bottom layer.** The phone's battery plate touches it, so a scratch in the solder mask could short a signal. The pogo tongue is the only exception. The generator enforces this rule. Keep it if you edit the layout.
- **Use one method only to change the board:** either work through the generator, or edit in KiCad and then run only `board/generator/build.sh outputs`. A full build overwrites the KiCad files. So hand edits in KiCad are lost at the next full build, unless you copy them into the generator by hand ([HARDWARE.md](HARDWARE.md), "Changing the board").
