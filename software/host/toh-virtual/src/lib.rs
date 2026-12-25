//! The virtual TOH: a cover's Pico 2 firmware (the same flash image the Pico
//! runs) in the RP2350 emulator, presented as a [`toh_client::Bus`]. A TOH
//! service can use it in place of the bus Symbiosis lends, and an app on top
//! sees a cover that is not there.
//!
//! The emulator plays the phone's side of the connection: I2C0 as the
//! controller at 0x58 (the firmware's target), the phone's 5 V on GP28 (through
//! the board's divider), INT read from GP19 (the board's REV 2 wiring by default, REV 1's with
//! `TOH_BOARD_REV=1` in the environment, matching the firmware build). It also plays the board: its TOH
//! memory (U5, a 24C16 EEPROM at 0x50-0x57, powered by the phone's 5 V; blank
//! when the virtual cover starts, like a new board's, until the phone's side
//! writes the descriptor as `toh_writer` does), the button (SW1) on GP16 and
//! the LED (D2) on GP18. The firmware could reach U5 as a controller too
//! (the emulated I2C0 is wired to it), but the template's doesn't.
//!
//! The emulator runs only while the caller drives it (each transfer runs it a
//! little; [`VirtualToh::run_ms`] runs it on purpose), so time on the cover
//! passes in steps, not in real time.

use std::io;
use std::sync::{Arc, Mutex};

use rp2350_emu::{
    peripherals::i2c::{ControllerPeer, TargetBusError},
    Config, Emulator,
};
use toh_client::{Bus, MEMORY_ADDRESS, TOH_ADDRESS};

const I2C_INSTANCE: u8 = 0;
/// The RP2350 system clock the firmware runs at (cycles per millisecond).
const CYCLES_PER_MS: u64 = 150_000;
const SLICE: u64 = 4096;
const MAX_WAIT_SLICES: usize = 1024;

/// The devkit board's pins, as the template firmware uses them.
pub mod pins {
    pub const BUTTON: u8 = 16;
    pub const INT: u8 = 19;
    /// The board's LED D2 (the firmware drives the Pico's own LED, GP25, alongside).
    pub const LED: u8 = 18;
    pub const PHONE_5V: u8 = 28;
}

/// U5: a 24C16 (2 kB as eight 256-byte blocks at 0x50-0x57, 16-byte write
/// pages), powered by the phone's 5 V. No write-cycle delay.
pub struct Eeprom {
    pub data: [u8; 2048],
    powered: bool,
    pointer: usize,
    /// The next byte written is the word address.
    want_word: bool,
    block: usize,
}

impl Eeprom {
    fn new() -> Self {
        Self {
            data: [0xFF; 2048],
            powered: true,
            pointer: 0,
            want_word: false,
            block: 0,
        }
    }

    fn start(&mut self, address: u16, read: bool) -> bool {
        let block = usize::from(address).wrapping_sub(usize::from(MEMORY_ADDRESS));
        if !self.powered || block >= 8 {
            return false;
        }
        self.block = block;
        self.want_word = !read;
        true
    }

    fn write(&mut self, byte: u8) -> bool {
        if self.want_word {
            self.pointer = self.block * 256 + usize::from(byte);
            self.want_word = false;
        } else {
            self.data[self.pointer] = byte;
            self.pointer = (self.pointer & !15) | ((self.pointer + 1) & 15); // wraps within the page
        }
        true
    }

    fn read(&mut self) -> u8 {
        let byte = self.data[self.pointer];
        self.pointer = (self.pointer + 1) % self.data.len();
        byte
    }
}

/// A TMP102 temperature sensor at 0x48 on the Pico's own I2C1 (GP2 SDA / GP3 SCL
/// on the board's J5), as in docs/BY_HAND.md's sensor example. Not on the board:
/// switch it on with [`VirtualToh::set_tmp102`] to try sensor code without one.
/// Register 0 is the temperature, 12-bit two's complement, left-justified.
#[derive(Default)]
pub struct Tmp102 {
    /// The temperature it reports, or `None` for no sensor (no ACK).
    pub celsius: Option<f64>,
    pointer: u8,
    want_pointer: bool,
    index: usize,
}

impl Tmp102 {
    pub const ADDRESS: u16 = 0x48;
    fn register(&self) -> u16 {
        match (self.pointer, self.celsius) {
            (0, Some(c)) => ((((c * 16.0).round() as i32).clamp(-2048, 2047) as i16) << 4) as u16,
            (1, _) => 0x60A0, // configuration register's power-on value
            _ => 0,
        }
    }
}

struct Tmp102Peer(Arc<Mutex<Tmp102>>);

impl ControllerPeer for Tmp102Peer {
    fn start(&mut self, address: u16, read: bool) -> bool {
        let mut t = self.0.lock().unwrap();
        if address != Tmp102::ADDRESS || t.celsius.is_none() {
            return false;
        }
        t.want_pointer = !read;
        t.index = 0;
        true
    }
    fn write(&mut self, byte: u8) -> bool {
        let mut t = self.0.lock().unwrap();
        if t.want_pointer {
            t.pointer = byte & 3;
            t.want_pointer = false;
        }
        true
    }
    fn read(&mut self) -> u8 {
        let mut t = self.0.lock().unwrap();
        let bytes = t.register().to_be_bytes();
        let b = bytes[t.index.min(1)];
        t.index += 1;
        b
    }
    fn stop(&mut self) {}
}

/// U5 as the emulated RP2350's I2C0 sees it while it is the controller.
struct EepromPeer(Arc<Mutex<Eeprom>>);

impl ControllerPeer for EepromPeer {
    fn start(&mut self, address: u16, read: bool) -> bool {
        self.0.lock().unwrap().start(address, read)
    }
    fn write(&mut self, byte: u8) -> bool {
        self.0.lock().unwrap().write(byte)
    }
    fn read(&mut self) -> u8 {
        self.0.lock().unwrap().read()
    }
    fn stop(&mut self) {}
}

pub struct VirtualToh {
    emulator: Emulator,
    phone_5v: bool,
    button_down: bool,
    memory: Arc<Mutex<Eeprom>>,
    tmp102: Arc<Mutex<Tmp102>>,
    /// INT at the last sample, and its rising edges since `take_int_pulses`.
    int_was: bool,
    int_pulses: u32,
    /// The board revision whose INT wiring to play: 2 (U8, GP19 high asserts) or 1 (Q1, GP19 low asserts).
    board_rev: u8,
}

/// The board revision to play: `TOH_BOARD_REV=1` for REV 1 boards, REV 2 otherwise (as the firmware's
/// `BOARD_REV`).
fn board_rev_from_env() -> u8 {
    match std::env::var("TOH_BOARD_REV").as_deref() {
        Ok("1") => 1,
        _ => 2,
    }
}

impl VirtualToh {
    /// Start the cover's firmware. `flash` is the flash image from 0x10000000
    /// (`toh-template.bin`, see `software/firmware/scripts/build.sh`); `bootrom`
    /// the RP2350 boot ROM, or `None` for the one pinned in the emulator crate
    /// (found at its build-time path: on a development machine).
    pub fn start(flash: &[u8], bootrom: Option<&[u8]>) -> io::Result<Self> {
        let mut emulator = Emulator::new(Config::default());
        let rom = match bootrom {
            Some(rom) => rom.to_vec(),
            None => rp2350_emu::load_pinned_silicon_bootrom()?,
        };
        emulator.load_bootrom(&rom);
        emulator.load_flash(flash);
        emulator.reset();
        emulator.core_mut(1).halt();
        let memory = Arc::new(Mutex::new(Eeprom::new()));
        emulator
            .bus
            .i2c_set_controller_peer(I2C_INSTANCE, Some(Box::new(EepromPeer(memory.clone()))));
        let tmp102 = Arc::new(Mutex::new(Tmp102::default()));
        emulator
            .bus
            .i2c_set_controller_peer(1, Some(Box::new(Tmp102Peer(tmp102.clone()))));
        let mut toh = Self {
            emulator,
            phone_5v: true,
            button_down: false,
            memory,
            tmp102,
            int_was: false,
            int_pulses: 0,
            board_rev: board_rev_from_env(),
        };
        toh.apply_inputs();
        // Boot, and the phone's settling time after it switches the 5 V on.
        toh.run_ms(100)?;
        Ok(toh)
    }

    /// The board's TOH memory (U5), to look at or preload.
    pub fn memory(&self) -> std::sync::MutexGuard<'_, Eeprom> {
        self.memory.lock().unwrap()
    }

    /// The phone reading (or writing) U5 directly: what Symbiosis does at attach.
    fn memory_transfer(
        &mut self,
        address: u8,
        out: &[u8],
        read_length: usize,
    ) -> io::Result<Vec<u8>> {
        let mut memory = self.memory.lock().unwrap();
        let nack = || io::Error::from_raw_os_error(6); // ENXIO, as the phone's bus reports it
        if !out.is_empty() {
            if !memory.start(address.into(), false) {
                return Err(nack());
            }
            for &b in out {
                memory.write(b);
            }
        }
        let mut bytes = Vec::with_capacity(read_length);
        if read_length > 0 {
            if !memory.start(address.into(), true) {
                return Err(nack());
            }
            for _ in 0..read_length {
                bytes.push(memory.read());
            }
        }
        Ok(bytes)
    }

    /// A TMP102 on the Pico's I2C1 at 0x48 reporting `celsius`, or `None` for no
    /// sensor (the default). For trying sensor code: the template doesn't read it.
    pub fn set_tmp102(&mut self, celsius: Option<f64>) {
        self.tmp102.lock().unwrap().celsius = celsius;
    }

    /// The phone's 5 V on the connector (GP28 through R23 / R24).
    pub fn set_phone_5v(&mut self, on: bool) {
        self.phone_5v = on;
        self.memory.lock().unwrap().powered = on;
        self.apply_inputs();
    }

    /// The board's button SW1 on GP16 (to GND when pressed).
    pub fn set_button(&mut self, down: bool) {
        self.button_down = down;
        self.apply_inputs();
    }

    /// The phone's INT line as the board makes it, only ever while the phone supplies 5 V
    /// (the driver runs on U6's 3.3 V):
    /// - REV 2: GP19 is U8's input and enable, which R26 holds low; U8 drives INT through
    ///   R21 / R22 while the firmware drives GP19 high.
    /// - REV 1: GP19 is Q1's gate, which R26 holds high, so Q1 pulls INT low unless the
    ///   firmware drives GP19 low; then R21 / R22 raise INT.
    pub fn int(&self) -> bool {
        self.phone_5v && self.int_pin_asserting()
    }

    /// The board revision whose INT wiring this plays (1 or 2).
    pub fn board_rev(&self) -> u8 {
        self.board_rev
    }

    /// Whether the firmware holds GP19 in the state that asserts INT (REV 2: driven high;
    /// REV 1: driven low), whatever the phone's 5 V.
    pub fn int_pin_asserting(&self) -> bool {
        let want = self.board_rev != 1;
        self.gp19_driven() == Some(want)
    }

    /// GP19's output (`Some(level)` while the firmware drives it, `None` while
    /// it's released).
    fn gp19_driven(&self) -> Option<bool> {
        let sio = &self.emulator.bus.sio;
        sio.gpio_bit_oe_get(pins::INT)
            .then(|| sio.gpio_bit_out_get(pins::INT))
    }

    /// Whether the firmware drives GP19 in a way the board must never see:
    /// - REV 1: high at all, which would back-feed U6 / U5 and the phone's 5 V pin through R26;
    /// - REV 2: high while the phone's 5 V is off (U8 unpowered: INT must stay low).
    pub fn int_pin_unsafe(&self) -> bool {
        self.gp19_driven() == Some(true) && (self.board_rev == 1 || !self.phone_5v)
    }

    /// The board's LED D2 (GP18).
    pub fn led(&self) -> bool {
        self.emulator.gpio_read(pins::LED)
    }

    /// How many times INT has gone high since the last call: the phone's INT is
    /// edge-triggered, and the cover pulses it once per event.
    pub fn take_int_pulses(&mut self) -> u32 {
        std::mem::take(&mut self.int_pulses)
    }

    /// Run the emulator, watching INT for rising edges (sampled every
    /// `SLICE * 16` cycles at most, about 0.44 ms: shorter than a pulse).
    fn step(&mut self, cycles: u64) -> io::Result<()> {
        let mut left = cycles;
        while left > 0 {
            let s = left.min(SLICE * 16);
            self.emulator.run(s).map_err(emulator_error)?;
            left -= s;
            let now = self.int();
            if now && !self.int_was {
                self.int_pulses += 1;
            }
            self.int_was = now;
        }
        Ok(())
    }

    /// Let the cover run for `ms` milliseconds of its own time.
    pub fn run_ms(&mut self, ms: u64) -> io::Result<()> {
        let mut left = ms * CYCLES_PER_MS;
        while left > 0 {
            let step = left.min(SLICE * 16);
            self.step(step)?;
            left -= step;
        }
        Ok(())
    }

    /// The cover's inputs are forced from outside: everything else on the
    /// GPIOs is whatever the firmware drives.
    fn apply_inputs(&mut self) {
        let mask = (1u32 << pins::BUTTON) | (1 << pins::PHONE_5V);
        let mut value = 0u32;
        if !self.button_down {
            value |= 1 << pins::BUTTON; // pulled up when not pressed
        }
        if self.phone_5v {
            value |= 1 << pins::PHONE_5V;
        }
        self.emulator.bus.gpio_external_mask = mask;
        self.emulator
            .bus
            .gpio_external_in
            .store(value, std::sync::atomic::Ordering::Relaxed);
    }

    fn start_transaction(&mut self, read: bool) -> io::Result<()> {
        self.emulator
            .bus
            .i2c_target_start(I2C_INSTANCE, TOH_ADDRESS, read)
            .map_err(|e| io::Error::other(format!("no answer at 0x{TOH_ADDRESS:02x}: {e:?}")))
    }

    fn stop(&mut self) -> io::Result<()> {
        self.emulator
            .bus
            .i2c_target_stop(I2C_INSTANCE)
            .map_err(bus_error)
    }

    fn write(&mut self, bytes: &[u8]) -> io::Result<()> {
        self.start_transaction(false)?;
        for (index, &byte) in bytes.iter().enumerate() {
            self.emulator
                .bus
                .i2c_target_write_byte(I2C_INSTANCE, byte)
                .map_err(bus_error)?;
            if index % 8 == 7 {
                self.step(SLICE)?;
            }
        }
        self.stop()?;
        self.step(SLICE * 4)?;
        Ok(())
    }

    /// One read transaction of `count` bytes, as a multi-byte i2c-dev read.
    fn read(&mut self, count: usize) -> io::Result<Vec<u8>> {
        self.start_transaction(true)?;
        let mut bytes = Vec::with_capacity(count);
        for _ in 0..count {
            bytes.push(self.read_byte()?);
        }
        self.stop()?;
        self.step(SLICE * 4)?;
        Ok(bytes)
    }

    fn read_byte(&mut self) -> io::Result<u8> {
        for _ in 0..MAX_WAIT_SLICES {
            match self.emulator.bus.i2c_target_read_byte(I2C_INSTANCE) {
                Ok(byte) => return Ok(byte),
                Err(TargetBusError::WouldBlock) => {
                    self.step(SLICE)?;
                }
                Err(error) => return Err(bus_error(error)),
            }
        }
        Err(io::Error::new(
            io::ErrorKind::TimedOut,
            "the virtual TOH did not serve the read",
        ))
    }
}

impl Bus for VirtualToh {
    fn transfer(&mut self, address: u8, out: &[u8], read_length: usize) -> io::Result<Vec<u8>> {
        if (MEMORY_ADDRESS..MEMORY_ADDRESS + 8).contains(&address) {
            return self.memory_transfer(address, out, read_length);
        }
        if address != TOH_ADDRESS {
            // What the phone's bus reports for an address nobody answers.
            return Err(io::Error::from_raw_os_error(6)); // ENXIO
        }
        self.write(out)?;
        let bytes = if read_length == 0 {
            Vec::new()
        } else {
            self.read(read_length)?
        };
        // Give the cover's tasks time between the client's polls.
        self.run_ms(1)?;
        Ok(bytes)
    }
}

fn bus_error(error: TargetBusError) -> io::Error {
    io::Error::other(format!("virtual TOH I2C transaction failed: {error:?}"))
}

fn emulator_error(error: impl std::fmt::Debug) -> io::Error {
    io::Error::other(format!("RP2350 emulator: {error:?}"))
}
