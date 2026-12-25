//! Mailbox between the I2C0 memory window and the application task.
//!
//! The phone reaches it through opcodes on the firmware's TOH target (0x58) (`protocol.rs`):
//!
//! * `0x40 <id> <command> <body>`: submit a command (see `commands.rs`) in a
//!   single I2C write. The reply is `<id>` followed by the command's payload.
//! * `0x10`, then read: the status block. Reads have no side effects.
//!   `0..4` magic `TOHS`, `4` version, `5` state, `6` error, `7` event,
//!   `8..10` reply length (little endian), `10..` the reply.
//! * `0x11 <len LE16>`, then read exactly `len` bytes of the status block.
//! * `0x02`: clear the event byte (and with it the INT line).
//!
//! State: 0 idle, 1 busy, 2 ready, 3 error. Ready and error persist until the
//! next submit. Error codes: 1 unknown command, 2 bad request, 3 failed.
//! Events are the application's own (the template: 1 button pressed).

use core::cell::RefCell;
use core::sync::atomic::{AtomicU32, Ordering};

use embassy_sync::blocking_mutex::Mutex;
use embassy_sync::blocking_mutex::raw::CriticalSectionRawMutex;
use embassy_sync::signal::Signal;

pub const MAX_MESSAGE: usize = 256;

/// The protocol version, as INFO reports it too (`commands::PROTOCOL_VERSION`).
const VERSION: u8 = crate::commands::PROTOCOL_VERSION;
const STATUS_HEADER: usize = 10;
pub const STATUS_LEN: usize = STATUS_HEADER + MAX_MESSAGE;

const STATE_IDLE: u8 = 0;
const STATE_BUSY: u8 = 1;
const STATE_READY: u8 = 2;
const STATE_ERROR: u8 = 3;

/// What a submitted request is (only commands in the template; kept as an
/// enum so an application can add its own kinds of request).
#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Kind {
    /// A command: `<id> <command> <body>`.
    Service,
}

struct Mailbox {
    kind: Kind,
    state: u8,
    error: u8,
    event: u8,
    request: [u8; MAX_MESSAGE],
    request_len: usize,
    response: [u8; MAX_MESSAGE],
    response_len: usize,
}

static MAILBOX: Mutex<CriticalSectionRawMutex, RefCell<Mailbox>> =
    Mutex::new(RefCell::new(Mailbox {
        kind: Kind::Service,
        state: STATE_IDLE,
        error: 0,
        event: 0,
        request: [0; MAX_MESSAGE],
        request_len: 0,
        response: [0; MAX_MESSAGE],
        response_len: 0,
    }));
static SUBMITTED: Signal<CriticalSectionRawMutex, ()> = Signal::new();

/// Copy the status block (header, then the reply when one is ready)
/// into `out`. The I2C handler serves reads from this copy, so a read touches
/// nothing but RAM.
pub fn snapshot(out: &mut [u8; STATUS_LEN]) {
    MAILBOX.lock(|cell| {
        let mailbox = cell.borrow();
        let len = if mailbox.state == STATE_READY {
            mailbox.response_len
        } else {
            0
        };
        out[..4].copy_from_slice(b"TOHS");
        out[4] = VERSION;
        out[5] = mailbox.state;
        out[6] = mailbox.error;
        out[7] = mailbox.event;
        out[8..10].copy_from_slice(&(len as u16).to_le_bytes());
        out[STATUS_HEADER..STATUS_HEADER + len].copy_from_slice(&mailbox.response[..len]);
        out[STATUS_HEADER + len..].fill(0);
    });
}

/// Clear the event byte and return what it was. Called from the I2C interrupt
/// handler, so it must not log.
pub fn ack_event() -> u8 {
    MAILBOX.lock(|cell| core::mem::take(&mut cell.borrow_mut().event))
}

/// The pending event (0: none).
pub fn event() -> u8 {
    MAILBOX.lock(|cell| cell.borrow().event)
}

/// Current state: 0 idle, 1 busy, 2 ready, 3 error.
#[allow(dead_code)] // not used by the template; for commands of your own
pub fn state() -> u8 {
    MAILBOX.lock(|cell| cell.borrow().state)
}

/// What `submit` did with a request. Some fields are only there to log while debugging.
#[derive(Clone, Copy)]
#[allow(dead_code)]
pub enum Submit {
    Busy {
        len: u16,
    },
    Malformed {
        len: u16,
        declared: Option<u32>,
    },
    Queued {
        kind: Kind,
        /// The command.
        code: u8,
        /// The request id.
        id: u8,
        len: u16,
    },
}

/// Queue a request for the application task. Called from the I2C interrupt handler,
/// so it must not log: the caller reports the outcome later.
pub fn submit(kind: Kind, message: &[u8]) -> Submit {
    let len = message.len() as u16;
    MAILBOX.lock(|cell| {
        let mut mailbox = cell.borrow_mut();
        if mailbox.state == STATE_BUSY {
            return Submit::Busy { len };
        }
        mailbox.response_len = 0;
        mailbox.error = 0;
        let declared = None;
        let well_formed = message.len() <= MAX_MESSAGE && message.len() >= 2;
        if !well_formed {
            mailbox.state = STATE_ERROR;
            mailbox.error = 2;
            return Submit::Malformed { len, declared };
        }
        mailbox.kind = kind;
        mailbox.request[..message.len()].copy_from_slice(message);
        mailbox.request_len = message.len();
        mailbox.state = STATE_BUSY;
        SUBMITTED.signal(());
        Submit::Queued {
            kind,
            code: message[1],
            id: message[0],
            len,
        }
    })
}

/// Application side: wait for a submission.
pub async fn wait_submitted() {
    SUBMITTED.wait().await;
}

/// Application side: copy the pending request out and wipe the mailbox copy.
pub fn take_request(buffer: &mut [u8; MAX_MESSAGE]) -> (Kind, usize) {
    MAILBOX.lock(|cell| {
        let mut mailbox = cell.borrow_mut();
        let len = mailbox.request_len;
        buffer[..len].copy_from_slice(&mailbox.request[..len]);
        mailbox.request.fill(0);
        mailbox.request_len = 0;
        (mailbox.kind, len)
    })
}

/// Application side: publish the outcome of the exchange.
pub fn complete(result: Result<&[u8], u8>) {
    match &result {
        Ok(response) => log::debug!("mailbox: ready, {} byte reply", response.len()),
        Err(code) => log::debug!("mailbox: error {}", code),
    }
    MAILBOX.lock(|cell| {
        let mut mailbox = cell.borrow_mut();
        match result {
            Ok(response) => {
                mailbox.response[..response.len()].copy_from_slice(response);
                mailbox.response_len = response.len();
                mailbox.state = STATE_READY;
            }
            Err(code) => {
                mailbox.error = code;
                mailbox.state = STATE_ERROR;
            }
        }
    });
}

/// Counts `set_event` calls, so INT can be pulsed once per event, even when an
/// event replaces another with the same code.
static EVENT_SEQ: AtomicU32 = AtomicU32::new(0);

/// Application side: record an event for the phone (it reads it with the status).
pub fn set_event(event: u8) {
    log::debug!("mailbox: event {:02x} recorded", event);
    MAILBOX.lock(|cell| cell.borrow_mut().event = event);
    EVENT_SEQ.fetch_add(1, Ordering::Relaxed);
}

/// How many events have been recorded since reset (wraps).
pub fn event_seq() -> u32 {
    EVENT_SEQ.load(Ordering::Relaxed)
}
