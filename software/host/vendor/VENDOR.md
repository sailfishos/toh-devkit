# Vendored: the picoem RP2350 emulator

`rp2350-emu` and `picoem-common` are from [0x4D44/picoem](https://github.com/0x4D44/picoem),
revision `8e20a82e64ef0a416e21af20edd964138ecd41be` (crate version 0.2.6), MIT OR Apache-2.0
(LICENSE-MIT, LICENSE-APACHE, UPSTREAM-NOTICE). They need Rust 1.88 or later. Upstream describes picoem as a personal research project with no maintenance commitment, so the copy here is the one the devkit relies on, with its fixes applied locally.

Changes from upstream:

- **I²C target peer** (`rp2350-emu/src/peripherals/i2c.rs`, `bus/mod.rs`): an API for something
  outside the emulator (the virtual phone) to talk to the RP2350's I²C target, as the phone talks
  to the template firmware.
- **I²C controller peer** (same files; `ControllerPeer`, `Bus::i2c_set_controller_peer`).
  Upstream's controller mode NACKs every address. With a peer attached, the RP2350's
  controller-mode transfers reach it byte by byte. The virtual TOH wires the board's EEPROM (U5)
  to it, so a firmware that tried to write U5 would show up in the demo (the template doesn't).
- **Armv8-M acquire / release instructions** (`rp2350-emu/src/core/execute_thumb32.rs`), which
  the firmware's atomics use.
- **WFE wake-up** (`rp2350-emu/src/lib.rs`): a core parked in WFE wakes when an enabled interrupt
  arrives.
- **aarch64 Linux** (`picoem-common/Cargo.toml`): `libc` is a dependency on every Linux, not only
  on x86_64. Its worker-thread pinning code is compiled on any Linux, so the crate didn't build for
  aarch64 Linux (the Jolla Phone).

## The boot ROM

`../roms/rp2350/` is the RP2350 boot ROM the emulator loads, from
[raspberrypi/pico-bootrom-rp2350](https://github.com/raspberrypi/pico-bootrom-rp2350)
(BSD-3-Clause; see UPSTREAM-NOTICE). `load_pinned_silicon_bootrom` finds it, hash-checked, by a path
fixed at build time (`CARGO_MANIFEST_DIR`), so that only works where the source tree is. On the phone,
the package installs the ROM as `/usr/share/toh-templated/rp2350-bootrom.bin`, and `toh-templated` and
`toh-template-ctl` load that.
