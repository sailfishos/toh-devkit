//! TOH template firmware for the Raspberry Pi Pico 2 on The Other Half devkit board.
//!
//! The phone's side: a small command mailbox on I2C0 at 0x58, SDA GP20 / SCL
//! GP21; INT on GP19; the phone's 5 V sensed on GP28. The TOH memory (the JTOH
//! descriptor the phone reads at 0x50) is the board's EEPROM, U5: the firmware
//! never touches it (it's written on the phone with Symbiosis's `toh_writer`).
//! The cover's side: `commands.rs`, which is the part to replace with your own.
//! Logs go over USB serial (CDC-ACM).

#![no_std]
#![no_main]

mod commands;
mod mailbox;
mod protocol;
mod slave;

use core::sync::atomic::Ordering;

use defmt_rtt as _;
use embassy_executor::Spawner;
use embassy_rp::gpio::{Flex, Input, Level, Output, Pull};
use embassy_rp::i2c_slave::{Config, I2cSlave};
use embassy_rp::interrupt::typelevel::{Binding, I2C0_IRQ};
use embassy_rp::interrupt::{self, InterruptExt, Priority};
use embassy_rp::peripherals::{I2C0, USB};
use embassy_rp::usb::{Driver, InterruptHandler as UsbInterruptHandler};
use embassy_rp::{bind_interrupts, i2c};
use embassy_time::{Duration, Timer};
use log::{debug, info, warn};
use panic_probe as _;

use crate::protocol::{Effect, TargetState};
use crate::slave::Event;

bind_interrupts!(struct Irqs {
    USBCTRL_IRQ => UsbInterruptHandler<USB>;
});

// The I2C0 vector is our own, in RAM (`slave.rs`), so it is not bound here.
// `I2cSlave::new` is only used to configure the pins, address and FIFO
// behaviour of I2C0 and never services the interrupt, but it asks for a
// binding to its handler: claim one that does not exist.
unsafe impl Binding<I2C0_IRQ, i2c::InterruptHandler<I2C0>> for Irqs {}

// Metadata visible through `picotool info`.
#[unsafe(link_section = ".bi_entries")]
#[used]
static PICOTOOL_ENTRIES: [embassy_rp::binary_info::EntryAddr; 4] = [
    embassy_rp::binary_info::rp_program_name!(c"TOH template firmware"),
    embassy_rp::binary_info::rp_program_description!(c"Pico 2 template for The Other Half devkit"),
    embassy_rp::binary_info::rp_cargo_version!(),
    embassy_rp::binary_info::rp_program_build_attribute!(),
];

/// Periodic proof of life with bus counters.
#[embassy_executor::task]
async fn heartbeat() {
    loop {
        Timer::after(Duration::from_secs(10)).await;
        info!(
            "alive, uptime {} s; i2c: {} writes, {} reads ({} bytes), {} errors, {} events dropped",
            embassy_time::Instant::now().as_secs(),
            slave::WRITES.load(Ordering::Relaxed),
            slave::READS.load(Ordering::Relaxed),
            slave::READ_BYTES.load(Ordering::Relaxed),
            slave::ERRORS.load(Ordering::Relaxed),
            slave::DROPPED_EVENTS.load(Ordering::Relaxed)
        );
    }
}

/// Log what the I2C interrupt handler queued; it cannot log itself.
#[embassy_executor::task]
async fn i2c_events() {
    loop {
        match slave::EVENTS.receive().await {
            Event::Write {
                len,
                opcode,
                source,
                effect,
                data: _,
            } => {
                debug!(
                    "i2c: write {} bytes, opcode {:02x} -> next read: {}",
                    len, opcode, source
                );
                match effect {
                    Effect::None => {}
                    Effect::Submit(mailbox::Submit::Queued { code, id, len, .. }) => {
                        debug!(
                            "mailbox: command {:02x} id {}, {} bytes -> busy",
                            code, id, len
                        )
                    }
                    Effect::Submit(mailbox::Submit::Busy { len }) => {
                        warn!("mailbox: command of {} bytes dropped, busy", len)
                    }
                    Effect::Submit(mailbox::Submit::Malformed { len, .. }) => {
                        warn!("mailbox: malformed command, {} bytes", len)
                    }
                    Effect::Ack(previous) => {
                        debug!("mailbox: event cleared (was {:02x})", previous)
                    }
                }
            }
            Event::Read {
                bytes,
                source,
                outcome,
            } => {
                debug!("i2c: read {} bytes of {} ({})", bytes, source, outcome)
            }
            Event::Abort { raw, flushed, .. } => warn!(
                "i2c: transfer abort [{}], {} unread bytes flushed",
                slave::AbortBits(raw),
                flushed
            ),
        }
    }
}

#[embassy_executor::task]
async fn usb_logger(driver: Driver<'static, USB>) {
    embassy_usb_logger::run!(4096, log::LevelFilter::Debug, driver);
}

#[embassy_executor::main(
    executor = "embassy_rp::executor::Executor",
    entry = "cortex_m_rt::entry"
)]
async fn main(spawner: Spawner) {
    let p = embassy_rp::init(Default::default());
    // INT first. GP19 is Q1's gate: Q1 pulls the phone's INT low while the gate
    // is high, and R26 holds it at U6's 3.3 V (on the phone's 5 V only). GP19 is
    // open-drain: driven low to assert INT, otherwise released (an input, no
    // pulls), never driven high. Driven high it would back-feed U6 / U5 and the
    // phone's 5 V pin through R26 whenever the Pico runs on USB with the
    // phone's 5 V off.
    //
    // REV 2 (feature "rev2"): GP19 is Q1's gate instead (Q1 switches Q2, which
    // drives INT from U6's 3.3 V); R26 holds it low (INT off) until the firmware
    // runs, and GP19 is push-pull: high asserts INT, low releases it. Driving it
    // high with the phone's 5 V off is harmless there: U6's 3.3 V is gone, so Q2
    // has nothing to switch onto INT.
    let mut int = Flex::new(p.PIN_19);
    int.set_pull(Pull::None);
    int.set_low(); // REV 1: the level it drives when enabled; REV 2: INT released
    #[cfg(not(feature = "rev2"))]
    int.set_as_input(); // released: INT not asserted
    #[cfg(feature = "rev2")]
    int.set_as_output(); // driven low: INT not asserted

    // The devkit board: phone I2C on GP20 (SDA) / GP21 (SCL), I2C0's second pin
    // pair. The phone provides the pull-ups on the TOH bus. Keep the RP2350's own
    // off (embassy's default is on): they would feed the phone's bus, and through
    // U5 its 5 V pin, while the phone's 5 V is off (docs/WARNINGS.md).
    let mut config = Config::default();
    config.addr = protocol::TARGET_ADDRESS.into();
    config.general_call = false;
    config.sda_pullup = false;
    config.scl_pullup = false;
    let _target = I2cSlave::new(p.I2C0, p.PIN_21, p.PIN_20, Irqs, config);
    // Everything else must be preemptible by the I2C0 interrupt (see slave.rs).
    interrupt::TIMER0_IRQ_0.set_priority(Priority::P3);
    interrupt::USBCTRL_IRQ.set_priority(Priority::P3);
    slave::move_vector_table_to_ram();
    slave::start(TargetState::new());

    // The cover's side.
    // The board's LED D2 (GP18, through R25) and the Pico 2's own (GP25, on the module)
    let led = [
        Output::new(p.PIN_18, Level::Low),
        Output::new(p.PIN_25, Level::Low),
    ];
    let button = Input::new(p.PIN_16, Pull::Up); // GP16: the board's button SW1, to GND
    let phone_5v = Input::new(p.PIN_28, Pull::None); // R23 / R24 divider from the phone's 5 V

    spawner.spawn(usb_logger(Driver::new(p.USB, Irqs)).unwrap());
    spawner.spawn(i2c_events().unwrap());
    spawner.spawn(heartbeat().unwrap());
    spawner.spawn(commands::run(led).unwrap());
    spawner.spawn(commands::io(button, phone_5v, int).unwrap());

    info!(
        "toh-template-fw {}: target at 0x{:02x}, SDA=GP20 SCL=GP21, INT=GP19, phone 5 V on GP28",
        env!("CARGO_PKG_VERSION"),
        protocol::TARGET_ADDRESS
    );
}
