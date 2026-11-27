//! `Bus` over an i2c-dev file descriptor lent by Symbiosis.

use std::fs::File;
use std::io::{self, Read, Write};
use std::os::fd::AsRawFd;
use std::thread::sleep;
use std::time::Duration;

use crate::Bus;

// From the Linux uapi.
const I2C_SLAVE: libc::c_ulong = 0x0703;

pub struct DevBus {
    file: File,
}

impl DevBus {
    pub fn new(file: File) -> Self {
        Self { file }
    }
}

fn transient(error: &io::Error) -> bool {
    matches!(
        error.raw_os_error(),
        Some(libc::EREMOTEIO | libc::ENXIO | libc::EAGAIN)
    )
}

/// `ENOENT` from the phone's I3C-backed bus means the device is not registered:
/// say so, since "No such file or directory" points nowhere.
fn explain(address: u8, error: io::Error) -> io::Error {
    if error.raw_os_error() == Some(libc::ENOENT) {
        io::Error::new(
            io::ErrorKind::NotFound,
            format!(
                "no I2C device registered at 0x{address:02x} on the TOH bus; the TOH \
                 config (tohs/<vendor>/<product>/*.yaml) needs `devices: - address: 0x{address:02x}`"
            ),
        )
    } else {
        error
    }
}

impl Bus for DevBus {
    /// i2c-dev's `write` and `read` are separate transactions with a STOP in
    /// between. The firmware's opcode protocol is stateless, so that is fine.
    fn transfer(&mut self, address: u8, out: &[u8], read_length: usize) -> io::Result<Vec<u8>> {
        // SAFETY: valid descriptor, and I2C_SLAVE takes the address as its argument.
        let selected = unsafe {
            libc::ioctl(
                self.file.as_raw_fd(),
                I2C_SLAVE as _,
                libc::c_ulong::from(address),
            )
        };
        if selected < 0 {
            return Err(explain(address, io::Error::last_os_error()));
        }
        // The firmware answers within microseconds, but allow a few transient
        // NACKs, for instance while it is still starting up.
        let mut attempt = 0;
        loop {
            match self.file.write_all(out) {
                Ok(()) => break,
                Err(error) if transient(&error) && attempt < 4 => {
                    attempt += 1;
                    sleep(Duration::from_millis(5));
                }
                Err(error) => return Err(explain(address, error)),
            }
        }
        if read_length == 0 {
            return Ok(Vec::new());
        }
        let mut buffer = vec![0u8; read_length];
        self.file.read_exact(&mut buffer)?;
        Ok(buffer)
    }
}
