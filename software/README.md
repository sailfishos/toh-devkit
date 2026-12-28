# The Other Half devkit software: the template

This is the software for a cover on The Other Half (TOH), the back-cover connector of the Jolla Phone (2026). It's a template: copy it and rename it as the starting point for your own cover. It has three parts:

| Part | What | Where |
|---|---|---|
| **Firmware** | Raspberry Pi Pico 2 firmware for the devkit board: a command mailbox for the phone, a button, the LED and INT | `firmware/` |
| **Service** | `toh-templated`: talks to the cover over the I²C bus Symbiosis lends and offers it to apps on D-Bus | `host/` |
| **App** | `harbour-toh-template`: a Sailfish OS app on top of the service | `app/` |

Symbiosis is the phone's TOH framework. When a cover is attached, it starts the cover's service and lends it the phone's I²C bus.

For development without hardware there is also the **virtual cover**. It runs the same firmware image in an RP2350 emulator (`host/toh-virtual`), and the service can use it in place of the real cover.

```
 app ──D-Bus (system bus)──▶ toh-templated ──▶ real TOH: I2C bus lent by Symbiosis
 org.sailfishos.TohTemplate1                └─▶ virtual TOH: the firmware in the emulator
```

The app knows only the service's D-Bus name. The service knows only the cover's protocol. For your own cover, swap in your firmware's commands, your service's methods and your app's page, and keep the rest.

## The TOH memory

When a cover is attached, the phone reads the cover's JTOH descriptor from the TOH memory at **0x50**. The descriptor holds the cover's IDs and names. The board's 10 kΩ ID resistor tells the phone which kind of memory to expect: an 8-bit addressed EEPROM, read in 256-byte blocks.

On the devkit board, the TOH memory is a real chip, **U5**: a 24C16 EEPROM at 0x50–0x57, powered from the phone's 5 V. So the phone finds the descriptor even when the Pico isn't running.

The firmware never touches U5. You write the descriptor into it once, on the phone, with Symbiosis's own tool:

1. The service package installs the template's descriptor as `/usr/share/toh-templated/toh-template-eeprom.bin`. It's built from `VENDOR_ID`, `PRODUCT_ID` and the names in `host/toh-client/src/lib.rs`. `host/toh-client/src/image.rs` builds the image, and `toh-template-ctl eeprom-image FILE` writes it to a file.
2. Put the board on the phone. Install Symbiosis's TOH tools from the phone's repositories with `devel-su pkcon install symbiosis-tools`. Then run `devel-su toh_writer /usr/share/toh-templated/toh-template-eeprom.bin`. `toh_writer` waits for the board, switches its 5 V on, writes U5 at 0x50 in 16-byte pages and reads it back.
3. Shut the phone down and switch it on again (or take the board off and fit it again), because the phone reads U5 only at start-up or attach. With the development package installed, `devel-su toh-template-ctl memory` shows whether U5 holds the template's descriptor (the release config keeps 0x50 out of the service's reach; the development package's `20-development.yaml` adds it).

You do this once per board. Do it again only when you change the IDs or names. It works the same way for a kit without a Pico, whatever microcontroller you wire in. `toh_reader`, in the same package, reads U5 back.

## The protocol

The phone talks to the firmware through a mailbox: it writes a command, polls the status, then reads the reply.

The firmware's own I²C target is at **0x58** (`TARGET_ADDRESS` in `firmware/src/protocol.rs`), clear of U5's 0x50–0x57. The TOH config (`host/packaging/toh/0000/0001/10-template.yaml`) registers 0x58 for the service under `devices:`; the development package's `20-development.yaml` adds 0x50, the TOH memory, for debugging. Symbiosis reads all the `.yaml` files in that folder in name order and adds their `access:` and `devices:` lists together. The first byte of every write is an opcode:

| Write | Then read | What |
|---|---|---|
| `40 <id> <command> <body>` | | submit a command |
| `10` | 10 bytes | status header: `TOHS`, version, state (0 idle, 1 busy, 2 ready, 3 error), error, event, reply length (LE16) |
| `11 <len LE16>` | `len` bytes | status header plus the reply, `<id> <payload>` |
| `02` | | clear the event (and with it INT) |

The template's commands are in `firmware/src/commands.rs`:
- `01` INFO
- `02` READ: button, phone 5 V, uptime, INT enabled
- `03` LED: `01` / `00` switches it; with no body, it asks for the LED's state
- `04` ECHO
- `05` EVENT
- `06` INT: 0 / 1 gives or takes back the phone's permission to raise INT. READ's last byte reports it.

The error codes are:
- 1: unknown command
- 2: bad request
- 3: failed. This is for commands of your own that can fail, e.g. a sensor that doesn't answer. The template's commands don't use it.

Event `01` means the board's button SW1 (GP16) was pressed. The phone finds events by polling the status (the service polls every 200 ms), and clears them with `02`. There is one event slot. A second event before the phone clears the first replaces it, so if you need every event, count or queue them in your own commands.

If you implement this on a microcontroller of your own ([docs/WITHOUT_PICO.md](../docs/WITHOUT_PICO.md)), follow these rules:
- Each write and each read is its own I²C transaction, with a STOP between them. The protocol keeps no state between transactions, except what the last write selected.
- Each write fixes how many bytes the next read takes: 10 for `10`, and the length given in `11`. Feed exactly that many and no more. Bytes left in a transmit FIFO when the phone stops would corrupt its next read.
- The reply length in the status header counts the reply's `<id>` byte too.
- A command submitted while the last one is still busy is dropped. Wait for state 2 or 3 (ready or error) and read the reply before submitting the next.
- An opcode you don't know selects nothing: answer reads with `0xFF`.
- Answer within microseconds. The phone doesn't wait for clock stretching.
- For long operations, such as an e-ink refresh or a slow sensor, reply at once that the operation started, and report completion as an event. That way no command stays busy for longer than the client's 2 s timeout.

**INT.** INT is the cover's interrupt line to the phone. The JP2601 spec (the TOH interface specification) keeps INT low by default. It lets a TOH raise INT only "once it has been given permission to use INT from the device", but doesn't say how. Here the permission is command `06`:
- After `06 01`, the cover pulses INT (GP19 high, through U8, for 1 ms) once for each event, and only while the phone supplies 5 V. It pulses again for a still-pending event when the phone's 5 V comes back or the phone grants INT again.
- INT is never held high. The phone's INT is edge-triggered, and the phone also reads INT to see the TOH attach (low) and go (high), so a held INT would look like the cover taken off.
- The default build is for REV 2 boards, the production board ("REV 2" on the back). The first test boards, REV 1, drive INT the other way round (GP19 low, through Q1): build for them with `BOARD_REV=1 scripts/build.sh` (feature `rev1`), and run the virtual cover with `TOH_BOARD_REV=1`. REV 1 firmware on a REV 2 board never raises INT, so the service falls back on polling. REV 2 firmware on a REV 1 board holds INT high whenever it isn't pulsing, which looks to the phone like the cover being taken off: don't.
- The permission lasts until `06 00` or until the Pico resets. Taking the cover off unpowers the Pico and so resets it, unless the Pico runs on USB: then the permission stays until `06 00`.
- toh-templated sends the permission with every poll, because a cover swapped between two polls has forgotten it. But the service doesn't wait for INT itself: it polls.
- Symbiosis 0.4.1 can deliver INT to the service: `SubscribeInterrupts`, with `access: interrupts:` in the TOH config. The template doesn't use it yet.
- A cover of your own that doesn't implement `06` still works, because the service carries on polling.

The template's identity is vendor `0x0000` (JP2601's development vendor ID) and product `0x0001`. Symbiosis finds the service's config at `/usr/share/tohd-1/tohs/0000/0001/`. Keep 0x0000 while you develop; a cover for sale gets its own IDs. To get a vendor ID of your own, JP2601 says to send a pull request to its documentation that adds a line to its vendor table. The ID is reserved once the pull request is merged ([JP2601](https://docs.sailfishos.org/Develop/Hardware/JP2601-TOH/)).

## Pins

| Pin | Use |
|---|---|
| GP20 / GP21 | I²C0 SDA / SCL: the phone's bus |
| GP19 | INT, through U8. **Drive GP19 high to raise INT** (only with the phone's permission, `06`); drive it low to release INT. R26 holds it low before the firmware runs. [docs/HARDWARE.md](../docs/HARDWARE.md), "INT, in one paragraph", explains why (REV 1 boards: the other way round, see "INT" above) |
| GP28 | the phone's 5 V present (R23 / R24 divider, about 2.5 V) |
| GP16 | the board's button SW1 (to GND; pin 21) |
| GP18 | the board's LED D2 through R25 (high = on; pin 24) |
| GP25 | the Pico 2's own LED (the template lights it with D2) |

## Build and try it

**Firmware.** Any machine with Rust can build it. The toolchain file adds the RP2350 target.

```sh
firmware/scripts/build.sh          # dist/toh-template.uf2 for the Pico, dist/toh-template.bin for the emulator
```

To flash `toh-template.uf2`:
1. Plug the Pico in over USB.
2. Hold BOOTSEL, tap reset (SW2), and let go of BOOTSEL.
3. Copy the file onto the `RP2350` drive.

**Logs and debugging.** The firmware logs over USB as a serial port (USB CDC). The port is `/dev/ttyACM0` on Linux and `/dev/cu.usbmodem*` on macOS. Read it with any terminal program, e.g. `screen /dev/ttyACM0` or `picocom /dev/ttyACM0`.

With a Raspberry Pi Debug Probe on J1, you can also flash and run the firmware with [probe-rs](https://probe.rs): run `cargo run --release` in `firmware/` (the runner is in `firmware/.cargo/config.toml`). A panic is printed only over the probe (defmt). Without a probe, a panicking Pico stops logging.

**Virtual cover, no hardware** (macOS or Linux):

```sh
cd host
cargo build --release -p toh-templated --features virtual-toh
./target/release/toh-template-ctl --virtual ../firmware/dist/toh-template.bin demo
```

`demo` runs every command against the emulated cover. It checks:
- U5: blank on a new board, left alone by the firmware, then written as `toh_writer` does
- the LED and the button
- INT: low until the phone allows it, then one pulse per event (never held)
- the 5 V sense on its pins.

The virtual board has a U5 too. It's a 24C16 model, blank at start, behind both the emulated RP2350's I²C0 and the phone's side.

For single commands, use `memory` (U5, compared with the template's descriptor), `info`, `read`, `led on`, `echo 6869`, `event 7`, `int on`, `status` or `ack`.

**Play with the virtual cover:** `./target/release/toh-template-ctl --virtual ../firmware/dist/toh-template.bin shell` keeps one virtual cover running and takes commands: `press` (the button), `status`, `ack`, `int on`, `led on`, `read`, `5v off` and the rest. After each command it shows the LED and INT.

**What the virtual cover simulates:** only the template's board:
- the phone's 5 V on GP28
- the button SW1 on GP16
- the LED D2 on GP18
- INT on GP19 (REV 2's wiring; REV 1's with `TOH_BOARD_REV=1`)
- the TOH memory U5
- the phone's side of the I²C bus.

There's also a simulated TMP102 temperature sensor on the Pico's own I²C1 at 0x48. It's off until you switch it on (`tmp102 21.5` in the shell, or `VirtualToh::set_tmp102`). It's for the sensor example in [docs/BY_HAND.md](../docs/BY_HAND.md), which the template itself doesn't include.

Nothing else is attached to the other GPIOs, SPI or UART. The emulated chip does have PWM and PIO, but nothing is wired to them. The emulator's ADC returns made-up values. So code for your own peripherals runs, but only the real board shows what it does.

To model a part of your own, add it to `host/toh-virtual/src/lib.rs`. Do it the way the TMP102 is done (a `ControllerPeer` on the emulator's I²C1) or the way the button is (`set_button` drives a GPIO). In the shell, `cmd 08` sends any command by number, before your client has a method for it.

**The service on a desktop session bus.** You need `dbus-daemon` and `gdbus`: the dbus and glib packages, or Homebrew's `dbus` and `glib`. On macOS the default session setup needs launchd, so start a bus first: `export DBUS_SESSION_BUS_ADDRESS=$(dbus-daemon --session --fork --print-address --address=unix:tmpdir=/tmp)`. Then:
1. Build the service with `cargo build --release -p toh-templated --features virtual-toh`.
2. Run `./target/release/toh-templated --session --virtual --firmware ../firmware/dist/toh-template.bin`.
3. Call it from another terminal, e.g. `gdbus call --session --dest org.sailfishos.TohTemplate1 --object-path /org/sailfishos/TohTemplate1 --method org.sailfishos.TohTemplate1.SetLed true`.

**For the phone's packages.** On your computer you need:
- rustup and Python 3, for the firmware
- Docker, for the phone binaries
- optionally the [Sailfish SDK](https://docs.sailfishos.org/Tools/Sailfish_SDK/) for the RPMs (without it, `package.sh` builds them in Docker too).

```sh
scripts/package.sh                 # dist/rpm/: toh-templated, toh-templated-virtual, harbour-toh-template
```

`package.sh` works in three steps:
1. It builds the firmware.
2. It builds the service as static aarch64 binaries in Docker (`host/scripts/build-phone.sh`). It uses Docker because the vendored emulator needs Rust 1.88 or later, and the SDK's Rust is 1.75. The firmware pins its own Rust in `firmware/rust-toolchain.toml`. The Docker build uses the version set in `host/scripts/build-phone.sh`.
3. `sfdk build` packages them. Set `SFDK_TARGET` to pick the build target. Without `sfdk`, it falls back to `rpmbuild` in Docker, with the same specs.

The first time, install the packages on the phone with `devel-su pkcon install-local …`. The packages keep their version (0.1.0-1), so after a rebuild, reinstall with `devel-su rpm -Uvh --replacepkgs …` and restart the service with `devel-su systemctl restart toh-templated`. The template has been tested on Sailfish OS 5.2. The service needs Symbiosis 0.2.2 or later.
- `toh-templated` and `harbour-toh-template`: with the cover attached, Symbiosis starts the service from `packaging/toh/0000/0001/10-template.yaml`. `devel-su toh-template-ctl info` talks to the cover directly. It runs as root because only root and the programs in the config's `access:` list may borrow the bus. Only one may borrow it at a time, so stop `toh-templated` first: `devel-su systemctl stop toh-templated`.
- **No kit?** Add `toh-templated-virtual`. It switches the service to the build that can run the virtual cover, and makes D-Bus start the service when the app calls it. It also installs the template firmware and the boot ROM. In the app, pull down and choose "Use a virtual cover". To run the demo on the phone, use `toh-template-ctl-virtual --virtual /usr/share/toh-templated/toh-template.bin demo`. It loads the installed boot ROM, `/usr/share/toh-templated/rp2350-bootrom.bin`. Install this package only on development phones: it lets any app replace the cover the service talks to. It talks to a real cover too, so it can stay installed while you develop on the board. Remove it to get the release service back.

## Limits of the protocol and the interface

- **One command carries at most 254 bytes** of body (`MAX_MESSAGE` in `firmware/src/mailbox.rs`, 256 with the id and the command). A reply carries at most 255 bytes of payload. Send larger data in chunks: put an offset in the body, and send one command per chunk.
- **Throughput:** the phone's bus runs at 400 kHz. Each command takes the mailbox's write, a status poll and a read. Expect a few tens of kB/s at best (an estimate, not a measurement). That's fine for sensors, buttons, an IR code or a small display image, and far too little for audio or video.
- **One event slot:** a second event before the phone clears the first replaces it. The service polls for events every 200 ms (`--event-interval`) rather than waiting for INT. So events arrive within about 200 ms, and only while the phone is awake.
- **What the TOH interface can't carry at all:** the interface has seven contacts: 5 V out, the charging input, GND, ID, INT, SDA and SCL ([docs/HARDWARE.md](../docs/HARDWARE.md), "The phone interface"). It carries no audio, no USB data and no radio antenna. It also carries no I3C devices through Symbiosis: the phone runs the bus in I3C mixed mode, but this board and Symbiosis carry only I²C devices. Put such parts behind the Pico, and send the phone only what it needs.

## Phone-side integration

The service runs as root on the system bus. Its D-Bus policy lets any user call it, so scripts and other apps can use the cover directly (before you ship a cover, see "Before you ship" below):
- **Drive the cover from the phone:** call the service from a shell script, a systemd user unit or an app, e.g. `dbus-send --system --print-reply --dest=org.sailfishos.TohTemplate1 /org/sailfishos/TohTemplate1 org.sailfishos.TohTemplate1.SetLed boolean:true`. That's how a notification light would switch the LED, from whatever watches for the phone event you want (missed calls, messages). Watching those events is up to you. The template doesn't include it.
- **React to the cover:** listen for the service's `Event` signal, e.g. `dbus-monitor --system "type='signal',interface='org.sailfishos.TohTemplate1',member='Event'"`, and act on the code.
- **Not covered by the template:** turning cover input into key presses on the phone (media keys, a keyboard), audio, and anything that needs the phone to wake for the cover.

## The service on D-Bus

The service is `org.sailfishos.TohTemplate1` at `/org/sailfishos/TohTemplate1`, on the system bus:

| Member | |
|---|---|
| `Info() → (y protocol, s firmware, y major, y minor)` | |
| `ReadInputs() → (b button, b phone_5v, u uptime_ms)` | |
| `Led() → b` | the LED's state now |
| `SetLed(b) → b` | |
| `Echo(ay) → ay` | |
| `Command(y command, ay body) → ay` | development builds (`virtual-toh`) only: any command, for your own before they get methods. Release builds answer "not supported": it would let any caller send any command |
| `Event(y code)` signal | something happened on the cover (the service clears it) |
| `Virtual` property (b) | the service is using a virtual cover |
| `StartVirtual()`, `StopVirtual()`, `SetVirtualButton(b)` | development builds (`virtual-toh`) only. `StartVirtual` runs the firmware the service was configured with (`--firmware`, set in the development package's systemd drop-in), not one the caller names |

**Never ship `virtual-toh` in a release package:** it lets a caller replace the cover the service talks to.

## Making it your own cover

The template runs under JP2601's development vendor ID (0x0000) and the template's own names. A cover you publish should have its own. Rename these together:

1. **The cover's IDs and names:** `VENDOR_ID`, `PRODUCT_ID`, `VENDOR_NAME` and `PRODUCT_NAME` in `host/toh-client/src/lib.rs`. Change these too if they apply:
   - `POWER_INPUT`, if your cover charges the phone through pogo pin 1 (the descriptor's `PI` flag)
   - the serial number, "0" in `template()` in `host/toh-client/src/image.rs`, if your covers need one each.

   These go into the descriptor image (`toh-template-eeprom.bin`) that you write into U5, and the service only talks to a cover with these IDs. Afterwards, write the new image into U5 with `toh_writer`. Vendor 0x0000 is JP2601's development ID: fine while you develop, but not for a cover others install.
2. **The TOH config:** move `host/packaging/toh/0000/0001/` to `host/packaging/toh/<vendor>/<product>/` (hex, as in `toh-client`). Set `toh_vendor` / `toh_product` at the top of `host/rpm/toh-templated.spec` to match. Then update the names, `access:` and `devices:` in the config's YAML.

   `cargo test` in `host/` checks that `toh-client`, the spec and the config directory agree on the IDs.
3. **The D-Bus name** `org.sailfishos.TohTemplate1` and its object path: change them to a name in your own domain. They appear in:
   - `host/toh-templated/src/main.rs`
   - `host/packaging/org.sailfishos.TohTemplate1.conf` and `host/packaging/virtual/org.sailfishos.TohTemplate1.service` (rename both files)
   - `host/rpm/toh-templated.spec`
   - the app: `app/qml/harbour-toh-template.qml`, `app/permissions/TohTemplate.permission`, `app/rpm/harbour-toh-template.spec`.
4. **The app:** `OrganizationName` and `ApplicationName` in `app/harbour-toh-template.desktop`, and the app's name (`harbour-toh-template` in the desktop file, the spec, the QML file name and `scripts/package.sh`). The `harbour-` prefix is only a convention here. The app depends on a system service and installs a sailjail permission (sailjail is Sailfish OS's app sandbox). So it can't go to the Jolla Store (Harbour) as it is. Publish the service and app as RPMs elsewhere, for example on OpenRepos or in a repository of your own.
5. **The service's name** (`toh-templated`, its unit and `/usr/libexec/toh/` paths), if you want your own. Change it in `host/packaging/`, the spec, and the YAML's `access:` list and `system-unit:`.

`git grep -n -e TohTemplate -e toh-template -e 0000/0001 -e VENDOR_ID` finds what's left.

### Before you ship

The template is set up for development. Before others install your cover, go through this list:
- **Who may call the service.** Its D-Bus policy (`host/packaging/org.sailfishos.TohTemplate1.conf`) lets any user call every method, and it broadcasts every `Event` to the whole system bus. Restrict the policy to the callers your cover needs, and expose only typed methods for what your cover does.
- **Keep the development parts out.** Release builds of the service don't have the virtual cover or the generic `Command` method; don't ship the `toh-templated-virtual` package, and keep its `20-development.yaml` (which gives the development binary bus access and adds the TOH memory, 0x50) out of your release.
- **The TOH memory.** Leave 0x50 out of your release config's `devices:`, as the template does, and consider tying U5's write-protect pin high on a board for sale (on the devkit it's tied to GND, so the memory stays writable).
- **The service's user.** The template's service runs as root, with systemd's basic hardening (`host/packaging/toh-templated.service`). Check whether yours can run as a dedicated user.
- **Logging.** The service logs each event's code to the journal, and the firmware logs command traffic over USB at debug level (`verbose-payloads` logs the data too). Log less in a release, especially for a cover that handles personal data.
- **Your firmware trusts the phone's bus.** Any controller on it can send any command. A cover that needs integrity (an authenticator, say) adds its own authentication on top of the protocol.
- **The TOH memory images.** The template's package installs its descriptor images (`toh-template-eeprom.bin`, `-pi.bin`) so devkit users can write their own board with `toh_writer`. A cover you sell usually has its TOH memory written at manufacture: then its package doesn't need them.
- **Packages.** Sign your RPMs and publish checksums for your firmware and packages.

## Status

- **Firmware:** builds for the RP2350 and runs in the emulator. The same image goes on the board's Pico 2.
- **Virtual cover:** `toh-template-ctl demo` passes (macOS and Linux, also in CI).
- **Service, app and virtual cover on the phone:** installed and run end to end (Sailfish OS 5.2).
- **Service with a real cover:** run on an earlier test board with a Pico 2 on a Jolla Phone (2026): Symbiosis identified it, `Info` answered, and the app switched the LED. On the devkit board, part of the first boards' bring-up.
- **Fresh installs:** both GETTING_STARTED routes (with an agent and by hand) were run from a fresh clone on macOS (Apple Silicon) and Ubuntu 24.04, without the Sailfish SDK.
- **Symbiosis parsing the template's descriptor:** a test in `host/toh-virtual/tests` (Linux only, because Symbiosis builds only there).
- **CI:** `scripts/ci.sh` builds the firmware, tests the host crates, runs the virtual demo and packages the RPMs on Ubuntu without the Sailfish SDK.

## Where the code comes from

Everything here is Jolla's, under the licence below, with two exceptions:
- `host/roms/rp2350/`: Raspberry Pi's RP2350 boot ROM
- `host/vendor/`: the picoem RP2350 emulator, with small changes listed in `host/vendor/VENDOR.md`.

## Licence

BSD-3-Clause, Copyright (c) 2026 Jolla Mobile Ltd: see the repository's `../LICENSES/`. Third-party licences are in `../LICENSES/THIRD-PARTY.txt`. Regenerate that file with `scripts/third-party.sh` after changing dependencies.
