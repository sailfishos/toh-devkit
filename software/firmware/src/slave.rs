//! The TOH's I2C target (0x58, `protocol::TARGET_ADDRESS`), served from the interrupt handler.
//!
//! The phone's controller is an I3C controller talking legacy I2C. It does not
//! wait for clock stretching, so a read request must be answered within a
//! couple of microseconds. That rules out the async executor (the phone read
//! one valid byte, then idle-high), and bench traces showed that even a plain
//! interrupt handler fails when it is cold: it runs from flash through the XIP
//! cache, which other tasks' work evicts, and it took locks. So:
//!
//! * the vector and the hot path live in RAM (`.data`), and
//! * the hot path touches nothing but RAM and the I2C registers: no locks, no
//!   calls into flash code, no logging. The status block is copied into the
//!   image when a read is selected, not read from the mailbox per byte.
//!
//! Everything after the first byte (writes, STOP, aborts, the timeline) runs
//! in ordinary functions. The logger task prints what they queue.

use core::sync::atomic::{AtomicU32, Ordering};

use embassy_rp::interrupt::{InterruptExt, Priority};
use embassy_sync::blocking_mutex::raw::CriticalSectionRawMutex;
use embassy_sync::channel::Channel;
use rp_pac::{self as pac, i2c::I2c};

use crate::protocol::{Effect, TargetState};

const COMMAND_CAPACITY: usize = 288;
/// Depth of the transmit FIFO, and so how much of an announced read is queued
/// at the first request (unless built with `slave-bytewise`).
#[cfg(not(feature = "slave-bytewise"))]
const TX_FIFO_DEPTH: usize = 16;
/// Interrupts traced after each write.
const TRACE_BUDGET: u8 = 24;

// TIMER0's raw low word: microseconds, the same clock as `embassy_time`.
#[inline(always)]
fn micros() -> u32 {
    pac::TIMER0.timerawl().read()
}

pub static WRITES: AtomicU32 = AtomicU32::new(0);
pub static READS: AtomicU32 = AtomicU32::new(0);
pub static READ_BYTES: AtomicU32 = AtomicU32::new(0);
pub static ERRORS: AtomicU32 = AtomicU32::new(0);
pub static DROPPED_EVENTS: AtomicU32 = AtomicU32::new(0);
/// What happened on the bus, for the logger task.
#[derive(Clone, Copy)]
#[allow(dead_code)] // some fields are only there to log while debugging
pub enum Event {
    Write {
        len: u16,
        opcode: u8,
        source: &'static str,
        effect: Effect,
        data: [u8; 16],
    },
    Read {
        bytes: u16,
        source: &'static str,
        outcome: &'static str,
    },
    Abort {
        raw: u32,
        flushed: u8,
        arbitration_lost: bool,
    },
}

/// One interrupt, recorded for the log: when, what the controller reported and
/// the FIFO state. Kept in a plain ring buffer, not sent through a channel:
/// waking the executor is far too slow for the interrupt handler. A debugging
/// aid: nothing reads it in the template (see `take_trace`).
#[derive(Clone, Copy)]
#[allow(dead_code)]
pub struct TraceEntry {
    pub micros: u32,
    pub raw: u32,
    pub tx_level: u8,
    pub pushed: u16,
    pub left: u16,
}

#[allow(dead_code)]
impl TraceEntry {
    pub const fn default_entry() -> Self {
        Self::ZERO
    }

    const ZERO: Self = Self {
        micros: 0,
        raw: 0,
        tx_level: 0,
        pushed: 0,
        left: 0,
    };
}

pub const TRACE_CAPACITY: usize = 32;

/// `IC_RAW_INTR_STAT` bits by name, for the log.
#[allow(dead_code)] // debugging aid, with the trace
pub struct IntrBits(pub u32);

impl core::fmt::Display for IntrBits {
    fn fmt(&self, f: &mut core::fmt::Formatter<'_>) -> core::fmt::Result {
        const NAMES: [&str; 13] = [
            "rx_under",
            "rx_over",
            "rx_full",
            "tx_over",
            "tx_empty",
            "rd_req",
            "tx_abrt",
            "rx_done",
            "activity",
            "stop_det",
            "start_det",
            "gen_call",
            "restart_det",
        ];
        let mut first = true;
        for (bit, name) in NAMES.iter().enumerate() {
            if self.0 & (1 << bit) != 0 {
                write!(f, "{}{}", if first { "" } else { "|" }, name)?;
                first = false;
            }
        }
        if first {
            write!(f, "-")?;
        }
        Ok(())
    }
}

/// `IC_TX_ABRT_SOURCE` bits by name, for the log.
pub struct AbortBits(pub u32);

impl core::fmt::Display for AbortBits {
    fn fmt(&self, f: &mut core::fmt::Formatter<'_>) -> core::fmt::Result {
        const NAMES: [(u32, &str); 8] = [
            (0, "7b_addr_noack"),
            (3, "txdata_noack"),
            (11, "master_dis"),
            (12, "arb_lost"),
            (13, "slvflush_txfifo"),
            (14, "slv_arblost"),
            (15, "slvrd_intx"),
            (16, "user_abrt"),
        ];
        let mut first = true;
        for (bit, name) in NAMES {
            if self.0 & (1 << bit) != 0 {
                write!(f, "{}{}", if first { "" } else { "|" }, name)?;
                first = false;
            }
        }
        if first {
            write!(f, "-")?;
        }
        Ok(())
    }
}

pub static EVENTS: Channel<CriticalSectionRawMutex, Event, 32> = Channel::new();

struct Slave {
    image: TargetState,
    command: [u8; COMMAND_CAPACITY],
    command_len: usize,
    reading: bool,
    /// Feed the FIFO only between a read request and the end of that read.
    /// Data written when no read is in progress makes the controller abort
    /// with MASTER_DIS and flush everything.
    feeding: bool,
    trace_left: u8,
    trace: [TraceEntry; TRACE_CAPACITY],
    trace_len: usize,
    read_source: &'static str,
    pushed: usize,
    flushed: usize,
    outcome: &'static str,
}

/// Owned by the interrupt handler. The only other accesses (`start`,
/// `take_trace`) run with interrupts masked.
static mut SLAVE: Option<Slave> = None;

fn emit(event: Event) {
    if EVENTS.try_send(event).is_err() {
        DROPPED_EVENTS.fetch_add(1, Ordering::Relaxed);
    }
}

impl Slave {
    /// Interrupt service. A read request comes first and nothing may delay
    /// it: the controller does not honour clock stretching, so the byte has to
    /// be in the FIFO within microseconds. Everything else follows.
    #[inline(always)]
    fn service(&mut self, regs: I2c) {
        let entered = micros();
        let status = regs.ic_raw_intr_stat().read();
        if status.rd_req() {
            self.answer_read_request(regs);
        }
        self.drain_receive(regs);
        #[cfg(not(feature = "slave-bytewise"))]
        if !status.rd_req() && self.feeding && status.tx_empty() && self.image.remaining() > 0 {
            self.refill(regs);
        }
        if status.tx_abrt() {
            self.abort(regs);
        }
        if status.rx_done() {
            regs.ic_clr_rx_done().read();
            self.stop_feeding(regs);
            if self.reading && self.outcome.is_empty() {
                self.outcome = "done";
            }
        }
        if status.stop_det() {
            regs.ic_clr_stop_det().read();
            self.stop_feeding(regs);
            self.process_write();
            self.finish_read(regs);
        }
        self.record(entered, status.0, regs);
    }

    #[inline(never)]
    fn record(&mut self, entered: u32, raw: u32, regs: I2c) {
        if self.trace_left > 0 && self.trace_len < TRACE_CAPACITY {
            self.trace_left -= 1;
            self.trace[self.trace_len] = TraceEntry {
                micros: entered,
                raw,
                tx_level: regs.ic_txflr().read().txflr(),
                pushed: self.pushed as u16,
                left: self.image.remaining() as u16,
            };
            self.trace_len += 1;
        }
    }

    #[inline(never)]
    fn drain_receive(&mut self, regs: I2c) {
        while regs.ic_status().read().rfne() {
            let data = regs.ic_data_cmd().read();
            // The controller keeps queueing bytes of the next write even if
            // the previous STOP has not been handled yet.
            if data.first_data_byte() && self.command_len > 0 {
                self.process_write();
            }
            if self.command_len < COMMAND_CAPACITY {
                self.command[self.command_len] = data.dat();
                self.command_len += 1;
            }
        }
    }

    /// The read is over: stop feeding.
    #[inline(never)]
    #[allow(unused_variables)]
    fn stop_feeding(&mut self, regs: I2c) {
        self.feeding = false;
        #[cfg(not(feature = "slave-bytewise"))]
        regs.ic_intr_mask()
            .modify(|mask| mask.set_m_tx_empty(false));
    }

    /// The TX-empty interrupt of a read longer than the FIFO: top it up with
    /// what is still announced, and stop asking once nothing is left.
    #[cfg(not(feature = "slave-bytewise"))]
    #[inline(never)]
    fn refill(&mut self, regs: I2c) {
        let used = usize::from(regs.ic_txflr().read().txflr());
        let count = TX_FIFO_DEPTH
            .saturating_sub(used)
            .min(self.image.remaining());
        for _ in 0..count {
            let byte = self.image.read_byte();
            regs.ic_data_cmd().write(|command| command.set_dat(byte));
            self.pushed += 1;
        }
        if self.image.remaining() == 0 {
            regs.ic_intr_mask()
                .modify(|mask| mask.set_m_tx_empty(false));
        }
    }

    /// Hand a completed write to the protocol, so the next read is ready.
    #[inline(never)]
    fn process_write(&mut self) {
        if self.command_len == 0 {
            return;
        }
        let len = self.command_len;
        self.command_len = 0;
        let effect = self.image.write(&self.command[..len]);
        self.trace_left = TRACE_BUDGET;
        let mut data = [0u8; 16];
        let shown = len.min(16);
        data[..shown].copy_from_slice(&self.command[..shown]);
        WRITES.fetch_add(1, Ordering::Relaxed);
        emit(Event::Write {
            len: len as u16,
            opcode: self.command[0],
            source: self.image.source_name(),
            effect,
            data,
        });
    }

    /// Push the next byte for a read request, as fast as possible.
    #[inline(always)]
    fn answer_read_request(&mut self, regs: I2c) {
        // A write followed by a repeated start has no STOP in between: finish
        // it first so the read returns what that write selected. Rare.
        if self.command_len != 0 || regs.ic_status().read().rfne() {
            self.drain_receive(regs);
            self.process_write();
        }
        self.feeding = true;
        let announced = self.image.remaining() > 0;
        let byte = if announced {
            self.image.read_byte()
        } else {
            0xFF
        };
        regs.ic_clr_rd_req().read();
        regs.ic_data_cmd().write(|command| command.set_dat(byte));
        #[allow(unused_mut)]
        let mut pushed = 1;

        // Queue the rest of the announced read, so the controller never has to
        // wait for a read request between bytes (a request holds SCL low, which
        // this controller only sometimes tolerates). Exactly the announced
        // bytes, up to the FIFO depth: nothing is left over when the controller
        // reads the announced length.
        #[cfg(not(feature = "slave-bytewise"))]
        while pushed < TX_FIFO_DEPTH && self.image.remaining() > 0 {
            let byte = self.image.read_byte();
            regs.ic_data_cmd().write(|command| command.set_dat(byte));
            pushed += 1;
        }

        // Bookkeeping after the bytes are on their way.
        if !self.reading {
            self.reading = true;
            self.read_source = self.image.source_name();
            self.pushed = 0;
            self.flushed = 0;
            self.outcome = "";
        }
        self.pushed += pushed;
        #[cfg(not(feature = "slave-bytewise"))]
        if self.image.remaining() > 0 {
            // A read longer than the FIFO: refill from the TX-empty interrupt.
            regs.ic_intr_mask().modify(|mask| mask.set_m_tx_empty(true));
        }
        if !announced {
            // Read past the announced length: one filler byte per request so
            // the request interrupt does not storm.
            self.outcome = "read past the announced length";
        }
    }

    /// The controller stopped reading early (the hardware flushed the unread
    /// bytes) or the transfer aborted for another reason.
    #[inline(never)]
    fn abort(&mut self, regs: I2c) {
        let source = regs.ic_tx_abrt_source().read();
        regs.ic_clr_tx_abrt().read();
        let flushed = source.tx_flush_cnt() as usize;
        // The controller ended the read; whatever was in the FIFO is gone.
        self.stop_feeding(regs);
        if flushed > 0 {
            self.image.rewind(flushed);
            self.flushed += flushed;
            if self.outcome.is_empty() {
                self.outcome = "stopped early";
            }
        }
        if source.arb_lost() {
            self.outcome = "arbitration lost";
        }
        if source.0 != 0 {
            ERRORS.fetch_add(u32::from(source.arb_lost()), Ordering::Relaxed);
            emit(Event::Abort {
                raw: source.0,
                flushed: flushed as u8,
                arbitration_lost: source.arb_lost(),
            });
        }
    }

    #[inline(never)]
    fn finish_read(&mut self, _regs: I2c) {
        if !self.reading {
            return;
        }
        self.reading = false;
        let bytes = self.pushed.saturating_sub(self.flushed);
        READS.fetch_add(1, Ordering::Relaxed);
        READ_BYTES.fetch_add(bytes as u32, Ordering::Relaxed);
        emit(Event::Read {
            bytes: bytes as u16,
            source: self.read_source,
            outcome: if self.outcome.is_empty() {
                "stopped"
            } else {
                self.outcome
            },
        });
    }
}

/// Copy out the interrupts recorded since the last call. A debugging aid: call
/// it from a task and log the entries to see what the phone's controller did.
#[allow(dead_code)]
pub fn take_trace(out: &mut [TraceEntry; TRACE_CAPACITY]) -> usize {
    // Interrupts masked: the handler owns SLAVE.
    cortex_m::interrupt::free(|_| {
        // SAFETY: interrupts are masked, so the handler cannot run.
        match unsafe { (*core::ptr::addr_of_mut!(SLAVE)).as_mut() } {
            Some(slave) => {
                let count = slave.trace_len;
                out[..count].copy_from_slice(&slave.trace[..count]);
                slave.trace_len = 0;
                count
            }
            None => 0,
        }
    })
}

/// The I2C0 interrupt vector (`cortex-m-rt` takes the symbol name `I2C0_IRQ`).
/// It sits in RAM, with the vector table, so a cold instruction cache cannot
/// delay it. Everything on the way to the first byte is inlined into it.
#[unsafe(export_name = "I2C0_IRQ")]
#[unsafe(link_section = ".data.i2c0_irq")]
#[inline(never)]
unsafe extern "C" fn i2c0_irq() {
    // SAFETY: the highest-priority interrupt that touches SLAVE; the only
    // other accesses mask interrupts.
    if let Some(slave) = unsafe { (*core::ptr::addr_of_mut!(SLAVE)).as_mut() } {
        slave.service(pac::I2C0);
    }
}

/// Copy the vector table to RAM. The first thing the core does on an
/// interrupt is to fetch its vector, from flash through the XIP cache.
pub fn move_vector_table_to_ram() {
    #[repr(C, align(512))]
    struct Vectors([u32; 80]);
    static mut RAM_VECTORS: Vectors = Vectors([0; 80]);

    cortex_m::interrupt::free(|_| {
        // SAFETY: interrupts are masked while the table is copied and VTOR
        // is switched; 16 exceptions and 52 interrupts fit in 80 entries.
        unsafe {
            let scb = &*cortex_m::peripheral::SCB::PTR;
            let source = scb.vtor.read() as *const u32;
            let target = core::ptr::addr_of_mut!(RAM_VECTORS) as *mut u32;
            core::ptr::copy_nonoverlapping(source, target, 80);
            scb.vtor.write(target as u32);
        }
        cortex_m::asm::dsb();
        cortex_m::asm::isb();
    });
}

/// Take over I2C0 after `I2cSlave::new` has configured the pins, address and
/// FIFO behaviour: install the image and unmask the interrupts this handler
/// uses. The handler runs at the highest priority.
pub fn start(image: TargetState) {
    cortex_m::interrupt::free(|_| {
        // SAFETY: interrupts are masked, so the handler cannot run.
        unsafe {
            *core::ptr::addr_of_mut!(SLAVE) = Some(Slave {
                image,
                command: [0; COMMAND_CAPACITY],
                command_len: 0,
                reading: false,
                feeding: false,
                trace_left: 0,
                trace: [TraceEntry::ZERO; TRACE_CAPACITY],
                trace_len: 0,
                read_source: "",
                pushed: 0,
                flushed: 0,
                outcome: "",
            });
        }
    });
    let regs = pac::I2C0;
    // `I2cSlave::new` does not set the SDA hold time (Embassy's master does,
    // the pico-sdk's `i2c_init` does before `i2c_slave_init`). Without it the
    // slave changes SDA a clock cycle after SCL falls, far inside the 300 ns an
    // I2C master expects. Same numbers as Embassy's master setup at 400 kHz.
    let clock = embassy_rp::clocks::clk_peri_freq();
    let period = (clock + 200_000) / 400_000;
    let low = period * 3 / 5;
    regs.ic_enable().write(|w| w.set_enable(false));
    while regs.ic_enable_status().read().ic_en() {}
    regs.ic_fs_spklen()
        .write(|w| w.set_ic_fs_spklen(if low < 16 { 1 } else { (low / 16) as u8 }));
    regs.ic_sda_hold()
        .modify(|w| w.set_ic_sda_tx_hold(((clock * 3) / 10_000_000 + 1) as u16));
    regs.ic_enable().write(|w| w.set_enable(true));
    // Receive interrupt at 8 bytes so long writes (a command with a body) never
    // overflow the 16-byte FIFO.
    regs.ic_rx_tl().write(|w| w.set_rx_tl(7));
    // Refill interrupt when 8 bytes are left (reads longer than the FIFO).
    regs.ic_tx_tl().write(|w| w.set_tx_tl(8));
    regs.ic_clr_intr().read();
    regs.ic_intr_mask().write(|mask| {
        mask.set_m_rx_full(true);
        mask.set_m_rd_req(true);
        mask.set_m_tx_abrt(true);
        mask.set_m_rx_done(true);
        mask.set_m_stop_det(true);
    });
    embassy_rp::interrupt::I2C0_IRQ.set_priority(Priority::P0);
}
