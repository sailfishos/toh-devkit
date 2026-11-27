//! The firmware's I2C target protocol, at 0x58 (`TARGET_ADDRESS`).
//!
//! The TOH memory the phone reads at 0x50 is a real chip on the devkit board (U5,
//! a 24C16 answering at 0x50-0x57), so the firmware stays off those addresses.
//! The firmware never touches U5: the cover's descriptor is written into it on
//! the phone, with Symbiosis's `toh_writer` (software/README, "The TOH memory").
//!
//! The first byte of every write is an opcode:
//!
//! * `0x10`, `0x11`, `0x40` and `0x02` reach the command mailbox (see
//!   `mailbox.rs` and `commands.rs`).
//! * Anything else selects nothing: reads return `0xFF`.
//!
//! There is no mode: each write selects what the next read returns.
//!
//! Each write also fixes how many bytes the next read takes (10 for the
//! status header, `0x11 <len>` for a longer status read).
//! The interrupt handler pushes exactly that many bytes, so nothing is left
//! in the transmit FIFO when the controller stops. Stale bytes would make the
//! hardware abort the next read to flush them, which a controller that does
//! not wait for clock stretching cannot survive.

/// This firmware's I2C target address on the phone's bus. 0x50-0x57 is U5,
/// the TOH memory. The phone's TOH config must list it (`devices:`).
pub const TARGET_ADDRESS: u8 = 0x58;

/// Length of the status header: magic, version, state, error, event, length.
const STATUS_HEADER: usize = 10;

#[derive(Clone, Copy)]
enum Source {
    Status,
    Nothing,
}

/// Side effect of a write, for logging.
#[derive(Clone, Copy)]
pub enum Effect {
    None,
    Submit(crate::mailbox::Submit),
    Ack(u8),
}

pub struct TargetState {
    /// Copy of the mailbox's status block taken when a status read is selected.
    status: [u8; crate::mailbox::STATUS_LEN],
    source: Source,
    position: usize,
    /// Bytes the next read is announced to take that have not been fed yet.
    remaining: usize,
}

impl TargetState {
    pub const fn new() -> Self {
        Self {
            status: [0; crate::mailbox::STATUS_LEN],
            source: Source::Status,
            position: 0,
            remaining: STATUS_HEADER,
        }
    }

    /// Apply a host write. Runs in the I2C interrupt handler, so it does not
    /// log: what it did is returned for the caller to report later.
    pub fn write(&mut self, bytes: &[u8]) -> Effect {
        let Some((&opcode, argument)) = bytes.split_first() else {
            return Effect::None;
        };
        self.position = 0;
        let (source, effect, remaining) = match opcode {
            0x10 => (Source::Status, Effect::None, STATUS_HEADER),
            0x11 => {
                let wanted = match argument {
                    [low, high, ..] => usize::from(u16::from_le_bytes([*low, *high])),
                    _ => STATUS_HEADER,
                };
                (
                    Source::Status,
                    Effect::None,
                    wanted.min(crate::mailbox::STATUS_LEN),
                )
            }
            0x40 => (
                Source::Status,
                Effect::Submit(crate::mailbox::submit(
                    crate::mailbox::Kind::Service,
                    argument,
                )),
                STATUS_HEADER,
            ),
            0x02 => (
                Source::Status,
                Effect::Ack(crate::mailbox::ack_event()),
                STATUS_HEADER,
            ),
            _ => (Source::Nothing, Effect::None, 0),
        };
        let _ = argument;
        self.source = source;
        self.remaining = remaining;
        if matches!(self.source, Source::Status) {
            // After any submit or acknowledge, so the copy shows its result.
            crate::mailbox::snapshot(&mut self.status);
        }
        effect
    }

    /// Bytes still owed to the current read.
    pub fn remaining(&self) -> usize {
        self.remaining
    }

    /// Name of what the next read returns, for logging.
    pub fn source_name(&self) -> &'static str {
        match self.source {
            Source::Status => "status",
            Source::Nothing => "nothing",
        }
    }

    /// Return the next byte of the selected source and advance. Runs in the
    /// I2C interrupt handler: plain RAM reads only, no locks.
    #[inline(always)]
    pub fn read_byte(&mut self) -> u8 {
        let byte = match self.source {
            Source::Status => self.status.get(self.position).copied().unwrap_or(0),
            Source::Nothing => 0xFF,
        };
        self.position += 1;
        self.remaining = self.remaining.saturating_sub(1);
        byte
    }

    pub fn rewind(&mut self, count: usize) {
        self.position = self.position.saturating_sub(count);
        self.remaining += count;
    }
}
