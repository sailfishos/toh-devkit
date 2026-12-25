# Getting started by hand (without an AI agent)

This is the step-by-step journey for doing everything yourself. The recommended path uses an AI coding agent: [GETTING_STARTED.md](GETTING_STARTED.md). Both get you to the same place, and you can switch between them at any step.

The devkit for The Other Half (TOH) is a board for the back of the Jolla Phone (2026), with a Raspberry Pi Pico 2 on it. It comes with a software template: firmware for the Pico, a service on the phone, and an app. You can start before the kit arrives. The same firmware runs in a virtual cover (an emulator that stands in for the board), both on your computer and on the phone.

- **[HARDWARE.md](HARDWARE.md):** the board.
- **[software/README.md](../software/README.md):** the software.
- **[WARNINGS.md](WARNINGS.md):** what can harm the phone. Read it before you wire anything.

The steps follow the same three stages as [GETTING_STARTED.md](GETTING_STARTED.md):

- **Get set up** (steps 1 to 3): build, try the virtual cover and the phone, then the kit.
- **Prototype your idea** (steps 4 and 5): your own commands, the worked examples, parts on a breadboard.
- **Make it a board** (step 6).

Steps 1 and 2 work today, without the kit. The first boards are being tested for the first time now, and [OPEN_ISSUES.md](OPEN_ISSUES.md) lists what is still being checked.

## What you need

- A **Jolla Phone (2026)** with developer mode on and SSH enabled (Settings → Developer tools). The template has been tested on Sailfish OS 5.2.
- On the phone, [Symbiosis](https://github.com/sailfishos/symbiosis) version 0.2.2 or later. Symbiosis is the system service that detects a TOH (a cover on the phone's back), reads its memory and lends its I²C bus to the cover's own service. The phone's package manager installs it with the template.
- A computer running Linux or macOS (on Windows, use WSL 2), with:
  - [rustup](https://rustup.rs), for Rust. The firmware uses a pinned version (`software/firmware/rust-toolchain.toml`), which rustup installs by itself. The desktop demo needs stable Rust 1.88 or later (`rustup update stable`). The phone's binaries are built in Docker, with their own Rust.
  - Python 3. The firmware build uses it to write the .uf2 and .bin files.
  - [Docker](https://docs.docker.com/get-docker/), which builds the phone's binaries.
  - not the Sailfish SDK: Docker packages the RPMs too. If `sfdk` is installed, `package.sh` uses it for the packaging step instead.
  - optional: [probe-rs](https://probe.rs), to flash and debug over SWD with a Raspberry Pi Debug Probe.
- Flashing the Pico needs none of this. You copy a `.uf2` file onto the Pico's USB drive, which works from any computer, Windows included.
- Ready-built files: every push to the repository builds the firmware `.uf2` and the phone packages on GitHub Actions. Download them from the run's artifacts. A tagged release (`v…`) also attaches them to the release page.
- For the board: the kit, a small screwdriver and a micro-USB cable. The kit includes the two M1.4 × 3 mm screws that fix it to the phone. If you print the optional cover (`board/mech/`), it takes four M1.4 × 7 mm screws instead, which are not included.

## 1. Build the firmware

Clone this repository (on its GitHub page, **Code** gives the address to use with `git clone`), and run the commands below from its top folder, `toh-devkit`.

Everything else uses the firmware image, so build it first:

```sh
software/firmware/scripts/build.sh
```

That writes two files: `software/firmware/dist/toh-template.uf2` for the Pico, and `software/firmware/dist/toh-template.bin` for the emulator.

## 2. Before the kit: the virtual cover

### On your computer

```sh
cd software/host
cargo run --release -p toh-templated --features virtual-toh --bin toh-template-ctl -- \
    --virtual ../firmware/dist/toh-template.bin demo
```

This runs the template firmware in an RP2350 emulator and runs every command against it: the TOH memory, the LED, the button, INT (the interrupt line) and the 5 V sense. `demo passed` means everything works.

To play with it instead, run the same command with `shell` in place of `demo`. Then type commands:

- `press` presses the cover's button, and `status` shows the event. `hold` and `release` keep it down.
- `led on` and `int on` switch the LED and INT; `5v off` takes the phone's 5 V away.
- `run 1000` lets the firmware run for 1000 ms of emulated time; `pins` shows the LED and INT.
- `tmp102 21.5` puts a simulated temperature sensor on the Pico's I²C1 (see the sensor example).
- `help` lists all the commands, and `quit` stops.

The first `cargo run` compiles the host tools, which takes a minute or so; later runs start at once.

The shell shows the LED and INT after each command.

### On the phone

Build the packages. This builds the firmware again, and the phone's binaries in Docker:

```sh
software/scripts/package.sh        # software/dist/rpm/: toh-templated, toh-templated-virtual, harbour-toh-template
```

The first run downloads about 1.4 GB of Docker images and takes a few minutes; later runs take one or two. It ends by listing the three RPMs. On Linux, your user must be able to run Docker without sudo (the `docker` group: [Docker's post-install steps](https://docs.docker.com/engine/install/linux-postinstall/)).

Copy them to your home folder on the phone and install them as root. Use the home folder, not a shared folder like `/tmp`, because other programs could change a file there before you install it as root:

On your computer:

```sh
scp software/dist/rpm/*.rpm defaultuser@<phone>:
ssh defaultuser@<phone>
```

Then, in that SSH session on the phone:

```sh
devel-su pkcon install-local ~/toh-templated-0*.rpm ~/toh-templated-virtual-*.rpm ~/harbour-toh-template-*.rpm
```

The `0*` in `toh-templated-0*.rpm` matches the start of the version number, so it picks only the service package (`toh-templated-0.1.0-1.aarch64.rpm`) while the version starts with 0. A plain `toh-templated-*.rpm` would also match `toh-templated-virtual-0.1.0-1.aarch64.rpm`, which the next pattern names on its own.

`toh-templated-virtual` is the package that makes the cover virtual. **It's for development phones only:** it lets any app swap the cover the service talks to. Remove it with `devel-su rpm -e toh-templated-virtual` when you're done.

Open **TOH template** from the app grid, pull down and choose **Use a virtual cover**. Then tap **Press the virtual button**. The app shows the event, as it would for a real cover's button.

### Change the firmware and see it

1. Edit the firmware, for example what the button does: `software/firmware/src/commands.rs`.
2. Build it again (step 1).
3. Try it on your computer with the `demo` above, or on the phone:

   ```sh
   scp software/firmware/dist/toh-template.bin defaultuser@<phone>:
   ssh defaultuser@<phone> toh-template-ctl-virtual --virtual toh-template.bin demo
   ```

   `toh-template-ctl-virtual` comes with the `toh-templated-virtual` package.
4. To make the app use it, copy it over the installed one, on the phone: `devel-su cp ~/toh-template.bin /usr/share/toh-templated/toh-template.bin`. Reinstalling the package puts the packaged firmware back.
5. Switch the app's virtual cover off and on again.

### Change the service or the app and reinstall

The packages keep their version (0.1.0-1), so you reinstall them over the old ones and restart the service:

On your computer:

```sh
software/scripts/package.sh
scp software/dist/rpm/*.rpm defaultuser@<phone>:
ssh defaultuser@<phone>
```

Then, on the phone:

```sh
devel-su rpm -Uvh --replacepkgs ~/toh-templated-0*.rpm ~/toh-templated-virtual-*.rpm ~/harbour-toh-template-*.rpm
devel-su systemctl restart toh-templated
```

Then close and reopen the app. Alternatively, increase the number in `Release:` in the two spec files (`software/host/rpm/toh-templated.spec` and `software/app/rpm/harbour-toh-template.spec`), and `pkcon install-local` works as before.

## 3. The kit arrives

### The two kit variants

- **With Pico 2:** fully assembled, with the Pico 2 soldered on.
- **Without Pico 2:** everything except the Pico, and its pads come tinned. You can solder on a Pico 2, wire in a microcontroller of your own, or use the board with no microcontroller at all. See [WITHOUT_PICO.md](WITHOUT_PICO.md).

### Flash the Pico

Do this before you attach the board to the phone.

1. Plug the Pico into your computer over USB.
2. Hold the Pico's **BOOTSEL** button.
3. Tap **RESET** (SW2, south of the Pico).
4. Let go of BOOTSEL. The Pico shows up as a USB drive called `RP2350`. (Holding BOOTSEL while you plug the cable in does the same.)
5. Copy `software/firmware/dist/toh-template.uf2` onto it. The Pico restarts with the template.

On Linux the drive appears under `/media/$USER/RP2350` on a desktop; without a desktop, mount it yourself.

To check that it worked: the `RP2350` drive disappears, and the Pico shows up as a USB serial port instead. That is `/dev/ttyACM0` on Linux and `/dev/cu.usbmodem*` on macOS. On Linux, reading it needs the `dialout` group (`sudo usermod -aG dialout $USER`, then log in again). It prints `toh-template-fw …` and an "alive" line every 10 s (see "Logs and debugging" under "Build and try it" in [software/README.md](../software/README.md)).

With a Raspberry Pi Debug Probe, you can flash or debug over SWD instead. Plug its JST cable into **J1** (SWD).

### Install the service and the app

On the phone, install `toh-templated` and `harbour-toh-template` as in step 2.

You can keep `toh-templated-virtual` installed while you develop. It talks to the real board too, and the app switches between the real and the virtual cover. Remove it (`devel-su rpm -e toh-templated-virtual`) when you're done developing, because it lets any app swap the cover the service talks to.

### Fit the board

1. Lay the board on the phone's back, with the pogo tongue over the phone's pogo pins.
2. Put the kit's two M1.4 × 3 mm screws through MH1 (the board's south-west corner) and MH2 (the lobe next to the tongue), into the phone's two bottom screw inserts. Use screws no longer than 3.6 mm: the board is 1.6 mm thick and the phone's inserts are 2 mm deep.
3. Tighten the screws gently. They are what presses the tongue onto the pogo pins.

### First attach

The phone identifies the board by the descriptor in its TOH memory (U5). The descriptor is a small record with the cover's IDs and names, and the memory comes blank. You write it once, from the phone.

1. Attach the board. Nothing happens on the phone yet, because the memory is blank.
2. Over SSH, install Symbiosis's TOH tools from the phone's repositories, and write the template's descriptor with `toh_writer`:

   ```sh
   devel-su pkcon install symbiosis-tools
   devel-su toh_writer /usr/share/toh-templated/toh-template-eeprom.bin
   ```

   `toh_writer` waits for the board, switches its 5 V on, writes the memory and reads it back.

3. Shut the phone down (a full shutdown, not suspend) and switch it on again. The phone reads the memory only as it starts up or when a board is attached, and Symbiosis has no command to read it again. Removing the board and attaching it again works too, but needs the screwdriver.
4. The phone now finds the template and starts the service by itself.

What success looks like:

- The service is running and talks to the board. `dbus-send --system --print-reply --dest=org.sailfishos.TohTemplate1 /org/sailfishos/TohTemplate1 org.sailfishos.TohTemplate1.Info` prints the firmware's name and version.
- In the app, **Cover** shows the firmware ("TOH template firmware"), **Phone 5 V** says present, and the uptime counts up. Press SW1, and an event appears. Switch **LED**, and D2 lights.

If the app instead says "No cover: …", see "When something doesn't work" below.

To look at the board directly with `toh-template-ctl`, stop the service first. The service holds the board's bus while it runs, and only one program may borrow the bus at a time.

```sh
devel-su systemctl stop toh-templated
devel-su toh-template-ctl memory        # U5: magic "JTOH", vendor 0000 product 0001: the template's descriptor
devel-su toh-template-ctl info
devel-su systemctl start toh-templated
```

You only repeat the first attach after changing the cover's IDs or names. When you then write the new descriptor with `toh_writer`, stop `toh-templated` first, as above.

## 4. Make it yours

- **Identity:** set `VENDOR_ID`, `PRODUCT_ID` and the names in `software/host/toh-client/src/lib.rs`.
  - They go into the descriptor that you write into U5 with `toh_writer`. The service only talks to a cover with those IDs.
  - The template uses vendor 0x0000, the development vendor ID in JP2601, Jolla's specification for the TOH connector. Keep it while you develop.
  - The TOH config (`software/host/packaging/toh/<vendor>/<product>/`) lists the I²C addresses the phone may reach, under `devices:`. Add yours there.
  - Before you publish a cover of your own, go through the renaming checklist in [software/README.md](../software/README.md), "Making it your own cover".
- **Commands:**
  1. Replace the template's commands in `software/firmware/src/commands.rs`.
  2. Mirror them in `software/host/toh-client`.
  3. Give them D-Bus methods in the service (`software/host/toh-templated`).
  4. Show them in the app (`software/app/qml`).

  To try a new command before it has its own D-Bus method, use the service's generic `Command(y command, ay body)` method. It reaches any command ([software/README.md](../software/README.md), "The service on D-Bus"). It works only in development builds, the service in the `toh-templated-virtual` package. In release builds it refuses every call (`NotSupported`), because otherwise it would let any app send any command.

  Two practices keep the virtual cover useful ([software/README.md](../software/README.md), "What the virtual cover simulates"):
  - When you add a command, add a check for it to the virtual cover's `demo`, in `software/host/toh-templated/src/bin/toh-template-ctl.rs`.
  - When you add hardware, model it in the virtual cover, in `software/host/toh-virtual/src/lib.rs`: a GPIO part like the button and the LED, or an I²C part like the simulated TMP102. Then the demo checks more than the command bytes.
- **Wiring:** `board/board.json` lists every pin.
  - GP0–GP15 are on the north sockets (J5 / J6). On the board, each socket pin is marked with its name (`GP2`, `GND`…), not with J numbers.
  - GP26 and GP27, the free analogue inputs, are on J7, south of the Pico, with GND. GP17 and GP22 are bare pads on the Pico.
  - The board itself uses GP16 (button), GP18 (LED), GP19 (INT), GP20 / GP21 (the phone's I²C) and GP28 (5 V sense).
  - J2 carries 3.3 V, GND and VSYS. The 3.3 V comes from the board's own regulator, up to about 1 A. VSYS is about 4.7 V: the phone's 5 V after a diode, or USB's.
  - Everything on the board shares the phone's 5 V, which gives 1 A today (about 5 W). That is enough for 1 A at 3.3 V from J2 plus the Pico, with about 0.2 A left on VSYS.
  - J3 is a Qwiic connector on the phone's I²C bus. Qwiic / STEMMA QT boards plug in without soldering. Register their addresses in the TOH config, and read [WARNINGS.md](WARNINGS.md) about their pull-ups.
  - Solder jumpers JP1 / JP2, next to J7, come open. Close them with a blob of solder to put the phone's SDA / SCL on J7 ([HARDWARE.md](HARDWARE.md), "Headers and connectors").
  - Read [WARNINGS.md](WARNINGS.md) before you wire anything to the phone's lines.

### Worked example: a button-press counter

This example adds one new command, `07` PRESSES, and carries it through all four layers: firmware, client, service and app. It needs no new hardware, so you can try it in the virtual cover.

**1. Firmware** (`software/firmware/src/commands.rs`): count the presses and answer the command.

```rust
use core::sync::atomic::{AtomicBool, AtomicU32, Ordering};   // add AtomicU32

const CMD_PRESSES: u8 = 0x07;
/// How often SW1 has been pressed since the Pico started.
static PRESSES: AtomicU32 = AtomicU32::new(0);

// in handle()'s match, before `_ => Err(ERR_UNKNOWN)`:
        CMD_PRESSES => {
            out[..4].copy_from_slice(&PRESSES.load(Ordering::Relaxed).to_le_bytes());
            Ok(4)
        }

// in io(), where a press raises the event:
        if down && !was_down {
            mailbox::set_event(EVENT_BUTTON);
            PRESSES.fetch_add(1, Ordering::Relaxed);
        }
```

**2. Client** (`software/host/toh-client/src/lib.rs`): the command's number, and a method on `Toh`.

```rust
pub mod command {
    // ...
    pub const PRESSES: u8 = 0x07;
}

// inside `impl<B: Bus> Toh<B>`, next to `led()`:
    /// How often the cover's button has been pressed since the Pico started.
    pub fn presses(&mut self) -> Result<u32, Error> {
        let reply = self.command(command::PRESSES, &[])?;
        let bytes: [u8; 4] = reply.get(..4).and_then(|b| b.try_into().ok()).ok_or(Error::Malformed("PRESSES reply too short"))?;
        Ok(u32::from_le_bytes(bytes))
    }
```

**3. Service** (`software/host/toh-templated/src/main.rs`, next to `set_led`): a D-Bus method, `Presses() → u`.

```rust
    /// How often the cover's button has been pressed since the Pico started.
    async fn presses(&self) -> fdo::Result<u32> {
        self.core.with_toh(|toh| toh.presses()).await
    }
```

**4. App** (`software/app/qml/harbour-toh-template.qml` and `pages/MainPage.qml`): call it and show it.

```qml
    property int presses: 0                       // with the other properties
    // in refresh():
        service.call("Presses", [], function (n) { presses = n }, failed)

    // MainPage.qml, under "Uptime":
    DetailItem { label: "Presses"; value: app.presses }
```

To try the firmware and client half on your computer:

1. Add `Some("presses") => println!("{} presses", toh.presses()?),` to the `match` in `run_command` in `software/host/toh-templated/src/bin/toh-template-ctl.rs`, next to `Some("info")`.
2. Add a check to `demo` in the same file, as for the other commands: press once, then check that `presses()` returns 1.
3. Rebuild the firmware (step 1).
4. In `software/host`, run the shell (`cargo run --release -p toh-templated --features virtual-toh --bin toh-template-ctl -- --virtual ../firmware/dist/toh-template.bin shell`), then type `press` and `presses`. Each run starts a fresh virtual cover, so `presses` on its own command line (in place of `shell`) always says 0.

To see it in the app, package and reinstall ("Change the service or the app and reinstall"). Before the service has a method, `Command(7, [])` on D-Bus reaches the command too, but only in development builds (`toh-templated-virtual`).

### Worked example: a sensor on the Pico's own I²C

This example wires a TMP102 temperature sensor to the north sockets. The Pico reads it, and a new command, `08` SENSOR, returns its last reading. The client turns that reading into °C.

Wiring:

- The TMP102 answers at 0x48 with its ADD0 pin tied to GND. Most breakouts do that, or have a jumper for it.
- Leave ALERT unconnected.
- Wire its SDA to the socket marked `GP2` and its SCL to `GP3` (J5 pins 4 and 5). Not to the `SDA` / `SCL` printed south of the Pico: those are the phone's bus.
- Wire its GND and 3V3 to the sockets marked `GND` and `3V3`, next to `VSYS`.
- Add 4.7 kΩ pull-ups to 3V3 on SDA and SCL, unless the breakout has them.

This bus is the Pico's own, not the phone's. For another sensor, change the address, the register and the conversion from its datasheet.

**Firmware, `software/firmware/src/main.rs`:** bind I2C1's interrupt, open the bus and start a task.

```rust
use embassy_rp::peripherals::{I2C0, I2C1, USB};             // add I2C1

bind_interrupts!(struct Irqs {
    USBCTRL_IRQ => UsbInterruptHandler<USB>;
    I2C1_IRQ => i2c::InterruptHandler<I2C1>;                 // add
});

    // in main(), before the other spawns:
    // The Pico's own I2C1 for a sensor on J5: SDA GP2 (J5 pin 4), SCL GP3 (J5 pin 5).
    // Config::default() turns on the RP2350's internal pull-ups: fine here, on the Pico's own bus.
    // Never on the phone's bus (GP20 / GP21, and GP26 / GP27 with JP1 / JP2 closed).
    let sensor = i2c::I2c::new_async(p.I2C1, p.PIN_3, p.PIN_2, Irqs, i2c::Config::default());
    // Below the phone's I2C0 handler (slave.rs runs it at the top priority): the phone
    // doesn't wait, so nothing you add may delay that handler. Every interrupt you add, likewise.
    interrupt::I2C1_IRQ.set_priority(Priority::P3);
    spawner.spawn(commands::sensor(sensor).unwrap());
```

**Firmware, `software/firmware/src/commands.rs`:** the task, and the command.

```rust
use core::sync::atomic::{AtomicBool, AtomicU32, Ordering};   // add AtomicU32

const CMD_SENSOR: u8 = 0x08;
/// The sensor's last reading (raw), or u32::MAX if it didn't answer.
static SENSOR: AtomicU32 = AtomicU32::new(u32::MAX);

// in handle()'s match, before `_ => Err(ERR_UNKNOWN)`:
        CMD_SENSOR => {
            out[..4].copy_from_slice(&SENSOR.load(Ordering::Relaxed).to_le_bytes());
            Ok(4)
        }

/// Read the sensor on the Pico's own I2C1 once a second.
#[embassy_executor::task]
pub async fn sensor(mut i2c: embassy_rp::i2c::I2c<'static, embassy_rp::peripherals::I2C1, embassy_rp::i2c::Async>) {
    loop {
        let mut raw = [0u8; 2];
        let value = match i2c.write_read_async(0x48u16, [0x00], &mut raw).await {
            Ok(()) => u32::from(u16::from_be_bytes(raw)),
            Err(_) => u32::MAX,
        };
        SENSOR.store(value, Ordering::Relaxed);
        Timer::after(Duration::from_secs(1)).await;
    }
}
```

**Client, `software/host/toh-client/src/lib.rs`:** the command, and the conversion to °C.

```rust
pub mod command {
    // ...
    pub const SENSOR: u8 = 0x08;
}

    /// The TMP102's temperature in °C, or None if it didn't answer.
    pub fn temperature(&mut self) -> Result<Option<f64>, Error> {
        let reply = self.command(command::SENSOR, &[])?;
        let bytes: [u8; 4] = reply.get(..4).and_then(|b| b.try_into().ok()).ok_or(Error::Malformed("SENSOR reply too short"))?;
        let raw = u32::from_le_bytes(bytes);
        // TMP102: 12-bit two's complement, left-justified, so the signed 16-bit value / 256 is °C
        // (-25 °C reads as 0xE700). In its extended 13-bit mode (bit 0 set) shift by 3 instead.
        Ok((raw != u32::MAX).then(|| f64::from(raw as u16 as i16) / 256.0))
    }
```

The service and the app follow the press counter above:

- The service gets a `Temperature() → d` D-Bus method that calls `toh.temperature()`. It returns NaN for "no answer", because D-Bus has no "none".
- The app gets a line that shows "no answer" for NaN.

You can try it before the board arrives: the virtual cover has a simulated TMP102 on I²C1. After the firmware changes above, rebuild the firmware (step 1), then in the shell:

1. Type `tmp102 21.5`.
2. Wait a second (`run 1100`).
3. Type `cmd 08`. It returns the raw reading: `[80, 15, 00, 00]` is 0x1580, which is 21.5 °C.

`tmp102 off` makes the sensor go quiet, and the reading becomes `[ff, ff, ff, ff]`.

### Or: a Qwiic sensor read by the phone

A Qwiic sensor on J3 sits on the phone's bus, so the service reads it, not the Pico.

1. List its address in the TOH config (`software/host/packaging/toh/0000/0001/10-template.yaml`), under `devices:`. For a TMP102 that is `- address: 0x48`.
2. Read it through the bus the service has borrowed (`software/host/toh-templated/src/main.rs`):

```rust
    /// A Qwiic TMP102 on J3 at 0x48 (register 0, 2 bytes), in °C.
    async fn qwiic_temperature(&self) -> fdo::Result<f64> {
        self.core
            .with_toh(|toh| {
                let raw = toh.bus_mut().transfer(0x48, &[0x00], 2)?;
                Ok(f64::from(i16::from_be_bytes([raw[0], raw[1]])) / 256.0)
            })
            .await
    }
```

Most Qwiic boards carry their own pull-ups: read [WARNINGS.md](WARNINGS.md) first.

Both examples compile. The firmware one also runs in the virtual cover, against its simulated TMP102 (above). The Qwiic one can't, because the virtual cover has nothing on the phone's bus but the template and U5. What a real sensor does shows on the board.

## 5. Prototype on a breadboard

What to get, in short ([HARDWARE.md](HARDWARE.md), "Prototyping: what to get and how to wire it", has the full list):

- a half-size breadboard
- male-to-male jumper wires, because the board's sockets are female 2.54 mm headers
- 2.54 mm male pin headers
- 3.3 V breakout boards for your parts
- a few 4.7 kΩ resistors
- a multimeter

For example, here is the TMP102 sensor from the worked example above:

1. Remove the board from the phone and unplug its USB.
2. Put the TMP102 breakout on the breadboard. If its pin header came loose, solder it on first.
3. Run jumpers from the board's sockets:
   - `3V3` (the power socket marked `3V3 GND VSYS`) to the breakout's VCC
   - `GND`, next to it, to GND
   - `GP2` to SDA
   - `GP3` to SCL
   - If the breakout brings ADD0 out as a pin, wire it to GND too (the `GND` between `GP1` and `GP2`), for address 0x48. Leave ALERT unconnected.
4. If the breakout has no pull-ups on SDA / SCL, add 4.7 kΩ from each to 3V3. This is the Pico's own bus, not the phone's, so pull-ups belong here.
5. Plug the Pico into your computer's USB.
6. Check with the meter: you should see about 3.3 V between the breakout's VCC and GND.
7. Build the firmware with the sensor code (step 1) and flash it.
8. To see readings at your desk, add a log line to the sensor task (`log::info!("sensor {}", value);`) and watch the USB serial log. Once the board is back on the phone, read them through the service with command `08`.

For anything else:

- Take power from the socket marked `3V3 GND VSYS`.
- Take signals from the sockets marked `GP0`…`GP15`, and `GP26` / `GP27`.
- Never from the `SDA` / `SCL` printed south of the Pico: that's the phone's bus.
- The I²C1, SPI and UART pins are in [HARDWARE.md](HARDWARE.md), "Pinout".

Read the short version of [WARNINGS.md](WARNINGS.md) before you attach the board to the phone again.

## 6. Your own board

When the breadboard works, make it a PCB. You have two ways to start:

- Change this board through `board/generator/` ([HARDWARE.md](HARDWARE.md), "Changing the board").
- Start your own in KiCad from the phone-side circuit that every TOH needs ([HARDWARE.md](HARDWARE.md), "Designing your own TOH board").

Then:

1. Give the cover its own IDs and names ([software/README.md](../software/README.md), "Making it your own cover").
2. Have someone look over the design.
3. Order a small first run ([ORDERING.md](ORDERING.md)).

## When something doesn't work

- **`toh-template-ctl: No such file or directory (os error 2)`:** the firmware image isn't where the command says. Build the firmware first (step 1), and run the command from `software/host`.
- **The service says `the attached TOH is …, not this service's`:** a different cover is attached, such as another TOH, or a board that still has another cover's memory. Don't run `toh_writer` unless it's your devkit board: it would overwrite that cover's memory.
- **The phone ignores the board:** its TOH memory may still be blank. Write it with `toh_writer` ("First attach"), then shut the phone down and switch it on again (or remove the board and attach it again).
- **The app says the service isn't there:** with no board attached, the service only starts if `toh-templated-virtual` is installed. With a board, look at `devel-su journalctl -u toh-templated`.
- **The app won't open:** `libsailfishapp-launcher` must be installed, and `pkcon install-local` pulls it in. If it says "nothing provides libsailfishapp-launcher", the phone's package list is out of date. Run `devel-su pkcon refresh`, then install again.
- **Flashing does nothing:** hold BOOTSEL *while* tapping RESET, and let go after.

Questions and ideas: the [Sailfish OS forum's TOH category](https://forum.sailfishos.org/c/toh/30).
