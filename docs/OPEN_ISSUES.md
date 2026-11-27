# Bring-up checks and known limits

This page lists what's checked as the first devkit boards for The Other Half (TOH) are brought up, and what the board deliberately doesn't do. It's updated as bring-up goes.

## Bring-up checks

1. **The template on the board.** The firmware, service and app run with the virtual cover, on a computer and on the Jolla Phone (2026). On 26 November 2026 they also ran on an earlier test board with a Pico 2, on the phone: Symbiosis identified the cover after a phone restart, the service answered, and the app switched the LED, read back from the firmware. That board has no U5, no Q1 and no 5 V sense (its Pico answers for the TOH memory itself), so on the devkit board those parts are the first thing brought up.
2. **Fixing without a cover.** The board is held by two M1.4 screws in the phone's bottom inserts (MH1, MH2). To check:
   - that the pogo pads on the tongue's west side make reliable contact (MH2 is at its east end)
   - that 3 mm screws (1.0 mm board, 2 mm inserts) clamp it firmly
   - that plugging wires into the north sockets doesn't lift the tongue off the pins. The board's top edge isn't held.
3. **Writing the TOH memory with `toh_writer`.** Symbiosis's tool writes U5 from the phone ([BY_HAND.md](BY_HAND.md), "First attach"). To check on the board:
   - that `toh_writer` finds and writes U5 (16-byte pages at 0x50)
   - that the phone picks up the descriptor after a phone restart (shown on the earlier test board) or after the board is fitted again
   - U5's addressing, against the maker's datasheet.
4. **Charging through pin 1.** To check:
   - whether the phone needs the descriptor's `PI` flag before it takes power from a cover
   - the current it actually draws, against JP2601's limit of 1 A
   - whether a charging-only cover (no service) needs a TOH config on the phone.
5. **INT at power-up.** INT should stay low while the board powers up. But the Raspberry Pi Pico 2 starts from the same 5 V at the same moment. Until its 3.3 V is up, an unpowered GP19 may hold Q1's gate low, which would raise INT for about a millisecond. To check with a scope on INT during attach, three times: with no Pico, with an unflashed one, and with the template.
6. **The 3.3 V regulator (U7):** ripple and the response to a load step.
7. **D1 at 2 A:** its temperature, if the phone ever allows 2 A.
8. **The Pico's footprint.** To check:
   - that its alignment holes line up with a real Pico 2's mounting holes
   - that the tented vias under the module sit under its solder mask, not under the castellations.
9. **USB with the board on the phone.** The Pico's USB receptacle overhangs the board's right edge. To check that it clears the phone's frame.
10. **JLC's placement** (only if you order boards yourself). Check the rotations of U7, D1–D6, J1, J3 and, in the with-Pico variant, the Pico against JLC's placement preview ([ORDERING.md](ORDERING.md), "5. Placement preview").
11. **While the phone sleeps.** To check:
    - whether the phone keeps the cover's 5 V on
    - what an idle Pico draws from the phone's battery
    - whether an interrupt can wake the phone.

## Limits by design

1. **The template's service doesn't use INT yet.** Symbiosis 0.4.1 (November 2026) delivers interrupts to a subscribed service through `SubscribeInterrupts`. It sends one byte per interrupt, and the socket closes when the cover is removed. The template still polls for events every 200 ms instead. Moving to interrupts is the next step for the service. The JP2601 spec lets a TOH raise INT only "once it has been given permission to use INT from the device", without saying how. The template's own convention is a command (`06`) that its service sends.
2. **I²C at 400 kHz only.** Three things load the phone's SDA / SCL: the ESD diodes (about 80 pF each), the Qwiic connector's stub (about 30 mm per line) and the open JP1 / JP2 stubs. All are fine at 400 kHz. The board isn't designed for the phone's faster I3C mode.
3. **No ESD protection on the developer side.** The sockets, J1 (SWD) and the Pico's pads go straight to its GPIOs, as on any development board. Only the phone's lines have ESD diodes.
4. **No fuse on J2.** 3V3 is short-proof: U7 has a current limit and thermal shutdown. A short on VSYS is limited by the phone, or by the computer's USB port.
5. **Power budget.** The phone gives 1 A at 5 V today. That's a software limit; the board carries 2 A. The 1 A is shared by the Pico, J2's 3V3 (up to about 1 A at 3.3 V) and anything on VSYS.
6. **No prototyping area.** Circuits go on wires off the sockets and labelled pads, or on a small second board.
7. **Tracks under the Pico.** VSYS, 3V3 and the Qwiic connector's SDA / SCL run on the top layer under the module, under solder mask. Take care not to let solder wick under the module.
8. **J4, the phone's charging input,** has no ESD diode (its limits are in [WARNINGS.md](WARNINGS.md)).
