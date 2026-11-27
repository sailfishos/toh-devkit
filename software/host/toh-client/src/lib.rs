//! Talk to a TOH (The Other Half) running The Other Half devkit's template
//! firmware, over any [`Bus`]: the phone's real TOH bus (lent by Symbiosis,
//! [`i2cdev`]) or the virtual TOH (`toh-virtual`).
//!
//! The protocol is the template firmware's (`software/firmware/src/mailbox.rs`
//! and `commands.rs`): one I2C target at 0x58, the first byte of every write an
//! opcode:
//!
//! * `0x40 <id> <command> <body>`: submit a command.
//! * `0x10`, then read 10 bytes: the status header, `TOHS`, version, state
//!   (0 idle, 1 busy, 2 ready, 3 error), error, event, reply length (LE16).
//! * `0x11 <len LE16>`, then read exactly `len` bytes: header plus reply.
//! * `0x02`: clear the event (and with it the INT line).
//!
//! The cover's JTOH descriptor lives in the board's TOH memory (U5, a 24C16
//! EEPROM at 0x50, which Symbiosis reads at attach: [`Toh::memory`]). The
//! firmware doesn't touch it: [`image`] builds the descriptor, and Symbiosis's
//! `toh_writer` writes it to U5 on the phone, once.

use std::io;
use std::time::{Duration, Instant};

#[cfg(target_os = "linux")]
pub mod i2cdev;
pub mod image;
#[cfg(feature = "symbiosis")]
pub mod symbiosis;

/// The template firmware's I2C target address. 0x50-0x57 is the board's TOH
/// memory (U5), so the firmware stays off it.
pub const TOH_ADDRESS: u8 = 0x58;
/// The cover's identity, as its JTOH descriptor in U5 carries it ([`image`]).
/// The service only talks to a cover with these IDs. Change them together with
/// the spec's `toh_vendor` / `toh_product` and the TOH config directory: the
/// `identity_matches_packaging` test checks that they agree. 0x0000 is
/// JP2601's development vendor ID; a cover for sale gets its own IDs.
pub const VENDOR_ID: u16 = 0x0000;
pub const PRODUCT_ID: u16 = 0x0001;
/// The names in the descriptor, which the phone shows.
pub const VENDOR_NAME: &str = "The Other Half devkit";
pub const PRODUCT_NAME: &str = "Template TOH";
/// Whether the cover feeds the phone's charging input (pogo pin 1, J4): the
/// descriptor's `PI`. Set it for a charging or battery cover; the template
/// doesn't.
pub const POWER_INPUT: bool = false;
/// The TOH memory (the 10 kΩ ID: 8-bit addressed, 256-byte blocks): U5's first block.
pub const MEMORY_ADDRESS: u8 = 0x50;
pub const DESCRIPTOR_LEN: usize = 256;
const STATUS_HEADER: usize = 10;
const MAGIC: &[u8; 4] = b"TOHS";

pub const STATE_IDLE: u8 = 0;
pub const STATE_BUSY: u8 = 1;
pub const STATE_READY: u8 = 2;
pub const STATE_ERROR: u8 = 3;

/// The template's commands (`commands.rs`). Your cover adds its own.
pub mod command {
    pub const INFO: u8 = 0x01;
    pub const READ: u8 = 0x02;
    pub const LED: u8 = 0x03;
    pub const ECHO: u8 = 0x04;
    pub const EVENT: u8 = 0x05;
    pub const INT: u8 = 0x06;
}

/// The template's events.
pub mod event {
    pub const BUTTON: u8 = 0x01;
}

/// One I2C exchange with a target: write `out`, then (if `read_length > 0`)
/// read that many bytes. Two transactions with a STOP in between, as i2c-dev
/// does; the protocol is stateless between them.
pub trait Bus {
    fn transfer(&mut self, address: u8, out: &[u8], read_length: usize) -> io::Result<Vec<u8>>;
}

impl<B: Bus + ?Sized> Bus for &mut B {
    fn transfer(&mut self, address: u8, out: &[u8], read_length: usize) -> io::Result<Vec<u8>> {
        (**self).transfer(address, out, read_length)
    }
}

#[derive(Debug, thiserror::Error)]
pub enum Error {
    #[error("I2C: {0}")]
    Bus(#[from] io::Error),
    #[error("the TOH does not run the template protocol (status header {0:02X?})")]
    NotTemplate(Vec<u8>),
    #[error("the TOH rejected the command: error {0} ({name})", name = error_name(*.0))]
    Rejected(u8),
    #[error("the TOH did not answer within {0:?}")]
    Timeout(Duration),
    #[error("reply for request {got}, expected {expected}")]
    WrongReply { expected: u8, got: u8 },
    #[error("malformed reply: {0}")]
    Malformed(&'static str),
}

pub fn error_name(code: u8) -> &'static str {
    match code {
        1 => "unknown command",
        2 => "bad request",
        3 => "failed",
        _ => "the cover's own error code",
    }
}

#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Status {
    pub state: u8,
    pub error: u8,
    /// The cover's pending event, 0 for none.
    pub event: u8,
    pub reply_len: usize,
}

/// What `INFO` returns.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Info {
    pub protocol: u8,
    pub firmware_version: (u8, u8),
    pub firmware: String,
}

/// What `READ` returns.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Inputs {
    pub button: bool,
    pub phone_5v: bool,
    pub uptime_ms: u32,
    /// Whether the phone has allowed the cover to raise INT ([`Toh::enable_int`]).
    pub int_enabled: bool,
}

/// A TOH running the template protocol, over some bus.
pub struct Toh<B: Bus> {
    bus: B,
    next_id: u8,
    /// Between status polls while a command runs.
    pub poll_interval: Duration,
    pub timeout: Duration,
}

impl<B: Bus> Toh<B> {
    pub fn new(bus: B) -> Self {
        Self {
            bus,
            next_id: 1,
            poll_interval: Duration::from_millis(2),
            timeout: Duration::from_secs(2),
        }
    }

    /// The id the next command gets (1..=255). A service keeping one `Toh`
    /// per call carries it over, so replies never match a stale request.
    pub fn next_id(&self) -> u8 {
        self.next_id
    }

    pub fn set_next_id(&mut self, id: u8) {
        self.next_id = id.max(1);
    }

    pub fn bus_mut(&mut self) -> &mut B {
        &mut self.bus
    }

    pub fn into_bus(self) -> B {
        self.bus
    }

    /// The TOH memory's first 256 bytes, as Symbiosis reads them when the
    /// cover is attached (U5 at 0x50; the TOH config must list 0x50 under
    /// `devices:` for i2c-dev to reach it).
    pub fn memory(&mut self) -> Result<Vec<u8>, Error> {
        Ok(self.bus.transfer(MEMORY_ADDRESS, &[0x00], DESCRIPTOR_LEN)?)
    }

    pub fn status(&mut self) -> Result<Status, Error> {
        let header = self.bus.transfer(TOH_ADDRESS, &[0x10], STATUS_HEADER)?;
        parse_header(&header)
    }

    /// Clear the cover's event (it drops INT). Returns nothing: the status
    /// read before tells what the event was.
    pub fn ack_event(&mut self) -> Result<(), Error> {
        self.bus.transfer(TOH_ADDRESS, &[0x02], 0)?;
        Ok(())
    }

    /// Run one command and return its reply payload.
    pub fn command(&mut self, command: u8, body: &[u8]) -> Result<Vec<u8>, Error> {
        let id = self.next_id;
        self.next_id = self.next_id.wrapping_add(1).max(1);
        let mut out = Vec::with_capacity(3 + body.len());
        out.extend_from_slice(&[0x40, id, command]);
        out.extend_from_slice(body);
        self.bus.transfer(TOH_ADDRESS, &out, 0)?;
        let started = Instant::now();
        let status = loop {
            let status = self.status()?;
            match status.state {
                STATE_READY | STATE_ERROR => break status,
                _ if started.elapsed() > self.timeout => return Err(Error::Timeout(self.timeout)),
                _ => std::thread::sleep(self.poll_interval),
            }
        };
        if status.state == STATE_ERROR {
            return Err(Error::Rejected(status.error));
        }
        let total = STATUS_HEADER + status.reply_len;
        let len = (total as u16).to_le_bytes();
        let block = self
            .bus
            .transfer(TOH_ADDRESS, &[0x11, len[0], len[1]], total)?;
        parse_header(&block)?;
        let reply = &block[STATUS_HEADER..];
        let (&got, payload) = reply.split_first().ok_or(Error::Malformed("empty reply"))?;
        if got != id {
            return Err(Error::WrongReply { expected: id, got });
        }
        Ok(payload.to_vec())
    }

    pub fn info(&mut self) -> Result<Info, Error> {
        let reply = self.command(command::INFO, &[])?;
        if reply.len() < 3 {
            return Err(Error::Malformed("INFO reply too short"));
        }
        Ok(Info {
            protocol: reply[0],
            firmware_version: (reply[1], reply[2]),
            firmware: String::from_utf8_lossy(&reply[3..]).into_owned(),
        })
    }

    pub fn read_inputs(&mut self) -> Result<Inputs, Error> {
        let reply = self.command(command::READ, &[])?;
        if reply.len() < 6 {
            return Err(Error::Malformed("READ reply shorter than 6 bytes"));
        }
        Ok(Inputs {
            button: reply[0] != 0,
            phone_5v: reply[1] != 0,
            uptime_ms: u32::from_le_bytes([reply[2], reply[3], reply[4], reply[5]]),
            int_enabled: reply.get(6).is_some_and(|&c| c != 0),
        })
    }

    /// The LED's state now (the LED command with no body).
    pub fn led(&mut self) -> Result<bool, Error> {
        let reply = self.command(command::LED, &[])?;
        Ok(reply.first().copied().unwrap_or(0) != 0)
    }

    pub fn set_led(&mut self, on: bool) -> Result<bool, Error> {
        let reply = self.command(command::LED, &[u8::from(on)])?;
        Ok(reply.first().copied().unwrap_or(0) != 0)
    }

    pub fn echo(&mut self, data: &[u8]) -> Result<Vec<u8>, Error> {
        self.command(command::ECHO, data)
    }

    /// Give (or take back) the cover's permission to raise INT for its events
    /// (the JP2601 spec: a TOH raises INT only once the phone allows it).
    /// Returns the state now. It lasts until the cover's Pico resets.
    pub fn enable_int(&mut self, on: bool) -> Result<bool, Error> {
        let reply = self.command(command::INT, &[u8::from(on)])?;
        Ok(reply.first().copied().unwrap_or(0) != 0)
    }

    /// Make the cover raise an event, as if it had happened on the cover.
    pub fn raise_event(&mut self, code: u8) -> Result<(), Error> {
        self.command(command::EVENT, &[code]).map(|_| ())
    }
}

fn parse_header(header: &[u8]) -> Result<Status, Error> {
    if header.len() < STATUS_HEADER || &header[..4] != MAGIC {
        return Err(Error::NotTemplate(
            header.iter().take(STATUS_HEADER).copied().collect(),
        ));
    }
    Ok(Status {
        state: header[5],
        error: header[6],
        event: header[7],
        reply_len: usize::from(u16::from_le_bytes([header[8], header[9]])),
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A fake TOH answering one command, to test the client's sequencing.
    struct Fake {
        writes: Vec<Vec<u8>>,
        reply: Vec<u8>,
        busy_polls: usize,
    }

    impl Bus for Fake {
        fn transfer(&mut self, address: u8, out: &[u8], read_length: usize) -> io::Result<Vec<u8>> {
            assert_eq!(address, TOH_ADDRESS);
            self.writes.push(out.to_vec());
            let state = if self.busy_polls > 0 {
                STATE_BUSY
            } else {
                STATE_READY
            };
            let mut block = b"TOHS".to_vec();
            block.extend_from_slice(&[1, state, 0, 0]);
            let len = if state == STATE_READY {
                self.reply.len()
            } else {
                0
            };
            block.extend_from_slice(&(len as u16).to_le_bytes());
            match out[0] {
                0x40 => Ok(Vec::new()),
                0x10 => {
                    self.busy_polls = self.busy_polls.saturating_sub(1);
                    Ok(block)
                }
                0x11 => {
                    block.extend_from_slice(&self.reply);
                    assert_eq!(block.len(), read_length);
                    Ok(block)
                }
                _ => unreachable!(),
            }
        }
    }

    #[test]
    fn command_polls_then_reads_the_reply() {
        let mut toh = Toh::new(Fake {
            writes: vec![],
            reply: vec![1, 0xAB, 0xCD],
            busy_polls: 2,
        });
        toh.poll_interval = Duration::ZERO;
        assert_eq!(toh.echo(&[0xAB, 0xCD]).unwrap(), [0xAB, 0xCD]);
        let writes = &toh.bus_mut().writes;
        assert_eq!(writes[0], [0x40, 1, command::ECHO, 0xAB, 0xCD]);
        assert_eq!(writes.iter().filter(|w| w[0] == 0x10).count(), 3);
        assert_eq!(writes.last().unwrap(), &[0x11, 13, 0]);
    }

    /// The IDs above and the packaging's must agree, or Symbiosis doesn't find
    /// the cover's config.
    #[test]
    fn identity_matches_packaging() {
        fn hex_after(text: &str, key: &str) -> u16 {
            let at = text.find(key).unwrap_or_else(|| panic!("{key} not found")) + key.len();
            let digits: String = text[at..]
                .chars()
                .take_while(|c| c.is_ascii_hexdigit())
                .collect();
            u16::from_str_radix(&digits, 16).unwrap()
        }
        let spec = include_str!("../../rpm/toh-templated.spec");
        assert_eq!(
            hex_after(spec, "%global toh_vendor "),
            VENDOR_ID,
            "spec toh_vendor"
        );
        assert_eq!(
            hex_after(spec, "%global toh_product "),
            PRODUCT_ID,
            "spec toh_product"
        );
        let config = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
            .join(format!("../packaging/toh/{VENDOR_ID:04x}/{PRODUCT_ID:04x}"));
        assert!(
            config.is_dir(),
            "TOH config directory {} missing",
            config.display()
        );
    }

    #[test]
    fn power_input_sets_pi() {
        let base = image::Info {
            vendor_id: 1,
            product_id: 2,
            serial: "0",
            vendor_name: "v",
            product_name: "p",
            power_output: true,
            power_input: false,
        };
        let off = image::build(&base).unwrap();
        let on = image::build(&image::Info {
            power_input: true,
            ..base
        })
        .unwrap();
        let pi = |img: &[u8]| {
            let i = img.windows(3).position(|w| w == b"bPI").unwrap();
            img[i + 3]
        };
        assert_eq!((pi(&off), pi(&on)), (0xF4, 0xF5));
    }

    #[test]
    fn template_image_carries_the_identity() {
        let image = image::template();
        assert_eq!(&image[..4], b"JTOH");
        assert_eq!(u16::from_be_bytes([image[8], image[9]]), VENDOR_ID);
        assert_eq!(u16::from_be_bytes([image[10], image[11]]), PRODUCT_ID);
    }

    #[test]
    fn wrong_magic_is_reported() {
        assert!(matches!(
            parse_header(b"XXXX\x01\x02\x00\x00\x00\x00"),
            Err(Error::NotTemplate(_))
        ));
    }
}
