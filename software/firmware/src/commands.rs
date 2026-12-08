//! The template's application: what the phone can ask the TOH to do, and what
//! the TOH tells the phone on its own. Replace these with your cover's.
//!
//! A command is `<id> <command> <body>` (opcode `0x40`, see `mailbox.rs`); the
//! reply is `<id>` followed by the command's payload, or an error code:
//!
//! | Command | Body | Reply payload |
//! |---|---|---|
//! | `0x01` INFO | none | protocol version, firmware major, minor, then the firmware name (UTF-8) |
//! | `0x02` READ | none | button (0/1), phone 5 V present (0/1), uptime in ms (u32 LE), INT enabled (0/1) |
//! | `0x03` LED | 0 off / 1 on, or empty to ask | the LED state now (the board's D2 on GP18 and the Pico's own on GP25) |
//! | `0x04` ECHO | anything | the same bytes |
//! | `0x05` EVENT | an event code (1..=255) | none; raises that event as if the cover had |
//! | `0x06` INT | 0 disable / 1 enable | INT enabled now (0/1) |
//!
//! Errors: 1 unknown command, 2 bad request, 3 failed (for a command of yours that couldn't be carried out).
//!
//! Events: the cover sets an event byte (the template: `0x01` the button on
//! GP16, the board's SW1, was pressed). The phone finds it by polling the
//! status, and clears it with `0x02`. There is one event slot: a second event
//! before the phone has cleared the first replaces it. Count or queue in your
//! own commands if you need every one.
//!
//! INT: the JP2601 spec has a TOH keep INT low by default and raise it (max
//! 1.8 V) only "once it has been given permission to use INT from the device".
//! So the cover signals a pending event on INT only after the phone has sent
//! INT 1, and only while the phone supplies 5 V (GP28). The permission lasts
//! until INT 0 or the Pico resets (taking the cover off unpowers it).
//!
//! INT is a pulse ([`INT_PULSE`]), once per event, never held: the phone's INT
//! is edge-triggered, and it also reads INT to see the TOH attach (low) and go
//! (high), so a held INT would look like the cover taken off (Tomi, 2026-12-07).
//! The cover pulses again for a pending event when the phone's 5 V comes back
//! or the phone grants INT again, and for each new event (even one with the
//! same code).
//!
//! REV 2 boards (feature `rev2`): INT rests low through R22 alone; GP19 drives
//! Q1's gate (an N-FET), push-pull. GP19 HIGH turns Q1 on, which pulls the gate
//! of Q2 (a P-FET on U6's 3.3 V) low against R31, so Q2 drives INT to 1.65 V
//! through R21 / R22; LOW releases it. R26 (4.7k) holds Q1 off before the
//! firmware runs.
//!
//! REV 1 boards (the default build): INT is switched: GP19 is Q1's gate, and Q1 pulls INT low while
//! it is high, so GP19 LOW asserts INT. R26 holds the gate high from U6, the
//! TOH memory's 3.3 V regulator (on the phone's 5 V only); GP19 is open-drain
//! (driven low or released, never driven high, which would back-feed U6 / U5
//! and the phone's 5 V pin through R26). INT's high level comes only from U6's 3.3 V
//! (R21 / R22), which runs on the phone's 5 V, so the cover can't push current into an unpowered phone.

use core::sync::atomic::{AtomicBool, Ordering};

use embassy_rp::gpio::{Flex, Input, Output};
use embassy_time::{Duration, Instant, Timer};

use crate::mailbox::{self, MAX_MESSAGE};

pub const PROTOCOL_VERSION: u8 = 2;
pub const FIRMWARE_NAME: &str = "TOH template firmware";
/// How long one INT pulse lasts. Not yet checked against the phone's input
/// (FETs and resistors before the SoC, Tomi): check on the bench.
pub const INT_PULSE: Duration = Duration::from_millis(1);
pub const EVENT_BUTTON: u8 = 0x01;

const CMD_INFO: u8 = 0x01;
const CMD_READ: u8 = 0x02;
const CMD_LED: u8 = 0x03;
const CMD_ECHO: u8 = 0x04;
const CMD_EVENT: u8 = 0x05;
const CMD_INT: u8 = 0x06;

const ERR_UNKNOWN: u8 = 1;
const ERR_BAD_REQUEST: u8 = 2;

static BUTTON_DOWN: AtomicBool = AtomicBool::new(false);
static PHONE_5V: AtomicBool = AtomicBool::new(false);
/// The phone's permission to use INT (`0x06`).
static INT_ENABLED: AtomicBool = AtomicBool::new(false);

/// Commands from the phone, one at a time.
#[embassy_executor::task]
pub async fn run(mut led: [Output<'static>; 2]) {
    let mut request = [0u8; MAX_MESSAGE];
    let mut reply = [0u8; MAX_MESSAGE];
    loop {
        mailbox::wait_submitted().await;
        let (_kind, len) = mailbox::take_request(&mut request);
        let (id, command, body) = (request[0], request[1], &request[2..len]);
        reply[0] = id;
        match handle(command, body, &mut reply[1..], &mut led) {
            Ok(n) => mailbox::complete(Ok(&reply[..1 + n])),
            Err(code) => mailbox::complete(Err(code)),
        }
    }
}

fn handle(
    command: u8,
    body: &[u8],
    out: &mut [u8],
    led: &mut [Output<'static>; 2],
) -> Result<usize, u8> {
    match command {
        CMD_INFO => {
            let name = FIRMWARE_NAME.as_bytes();
            let major = env!("CARGO_PKG_VERSION_MAJOR").parse().unwrap_or(0);
            let minor = env!("CARGO_PKG_VERSION_MINOR").parse().unwrap_or(0);
            out[..3].copy_from_slice(&[PROTOCOL_VERSION, major, minor]);
            out[3..3 + name.len()].copy_from_slice(name);
            Ok(3 + name.len())
        }
        CMD_READ => {
            out[0] = u8::from(BUTTON_DOWN.load(Ordering::Relaxed));
            out[1] = u8::from(PHONE_5V.load(Ordering::Relaxed));
            out[2..6].copy_from_slice(&(Instant::now().as_millis() as u32).to_le_bytes());
            out[6] = u8::from(INT_ENABLED.load(Ordering::Relaxed));
            Ok(7)
        }
        CMD_LED => match body {
            [] => {
                out[0] = u8::from(led[0].is_set_high());
                Ok(1)
            }
            [state @ (0 | 1)] => {
                for l in led.iter_mut() {
                    l.set_level((*state == 1).into());
                }
                out[0] = *state;
                Ok(1)
            }
            _ => Err(ERR_BAD_REQUEST),
        },
        CMD_ECHO => {
            out[..body.len()].copy_from_slice(body);
            Ok(body.len())
        }
        CMD_EVENT => match body {
            [code] if *code != 0 => {
                mailbox::set_event(*code);
                Ok(0)
            }
            _ => Err(ERR_BAD_REQUEST),
        },
        CMD_INT => match body {
            [state @ (0 | 1)] => {
                INT_ENABLED.store(*state == 1, Ordering::Relaxed);
                out[0] = *state;
                Ok(1)
            }
            _ => Err(ERR_BAD_REQUEST),
        },
        _ => Err(ERR_UNKNOWN),
    }
}

/// The cover's own inputs and the INT line, every 10 ms.
#[embassy_executor::task]
pub async fn io(button: Input<'static>, phone_5v: Input<'static>, mut int: Flex<'static>) {
    let mut was_down = false;
    let mut last_raw = false;
    // The event (its `event_seq`) INT last pulsed for, while INT may be used.
    let mut signalled: Option<u32> = None;
    loop {
        // To GND when pressed, pulled up otherwise. Debounced: a change counts
        // once two samples 10 ms apart agree.
        let raw = button.is_low();
        let down = if raw == last_raw { raw } else { was_down };
        last_raw = raw;
        let powered = phone_5v.is_high();
        if down && !was_down {
            mailbox::set_event(EVENT_BUTTON);
        }
        was_down = down;
        BUTTON_DOWN.store(down, Ordering::Relaxed);
        PHONE_5V.store(powered, Ordering::Relaxed);
        let seq = mailbox::event_seq();
        let usable = mailbox::event() != 0 && powered && INT_ENABLED.load(Ordering::Relaxed);
        if !usable {
            signalled = None;
        } else if signalled != Some(seq) {
            assert_int(&mut int);
            Timer::after(INT_PULSE).await;
            release_int(&mut int);
            signalled = Some(seq);
        }
        Timer::after(Duration::from_millis(10)).await;
    }
}

/// REV 1: open-drain, GP19 driven low asserts INT (Q1 off). Never driven high
/// (see main.rs).
#[cfg(not(feature = "rev2"))]
fn assert_int(int: &mut Flex<'static>) {
    int.set_as_output();
}

/// REV 1: released, R26 holds Q1 on: INT low.
#[cfg(not(feature = "rev2"))]
fn release_int(int: &mut Flex<'static>) {
    int.set_as_input();
}

/// REV 2: push-pull into Q1's gate, high asserts INT (through Q2).
#[cfg(feature = "rev2")]
fn assert_int(int: &mut Flex<'static>) {
    int.set_high();
}

/// REV 2: low, Q1 and Q2 off: INT low through R22.
#[cfg(feature = "rev2")]
fn release_int(int: &mut Flex<'static>) {
    int.set_low();
}
