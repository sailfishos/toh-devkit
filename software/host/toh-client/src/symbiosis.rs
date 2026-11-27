//! The real TOH bus on a Jolla Phone: Symbiosis (the phone's TOH daemon)
//! lends its i2c-dev device over D-Bus to the programs a TOH's config allows
//! (`access: i2c-dev:` in `/usr/share/tohd-1/tohs/<vendor>/<product>/*.yaml`).
//!
//! The interface is Symbiosis's `org.sailfishos.tohd1.Toh` (its
//! `src/dbus/proxy.rs`), repeated here so this crate does not depend on
//! Symbiosis itself.

#[cfg(target_os = "linux")]
use zbus::Connection;
use zbus::{proxy, zvariant::OwnedFd};

#[proxy(
    interface = "org.sailfishos.tohd1.Toh",
    default_service = "org.sailfishos.tohd1",
    default_path = "/org/sailfishos/tohd1/toh"
)]
pub trait Toh {
    #[zbus(property)]
    fn vendor_id(&self) -> zbus::Result<u16>;

    #[zbus(property)]
    fn product_id(&self) -> zbus::Result<u16>;

    /// Empty when the TOH has none.
    #[zbus(property)]
    fn vendor_name(&self) -> zbus::Result<String>;

    /// Empty when the TOH has none.
    #[zbus(property)]
    fn product_name(&self) -> zbus::Result<String>;

    /// Borrow i2c-dev access to the TOH's I²C bus. Only one process at a time.
    fn borrow_i2c_dev_access(&self) -> zbus::Result<OwnedFd>;

    /// Give it back.
    fn return_i2c_dev_access(&self) -> zbus::Result<()>;
}

/// Borrow the TOH bus from Symbiosis on the system bus, run `f` on it, and
/// give it back (also when `f` fails).
#[cfg(target_os = "linux")]
pub async fn with_bus<T>(
    system: &Connection,
    f: impl FnOnce(&mut crate::i2cdev::DevBus) -> T,
) -> zbus::Result<T> {
    let toh = TohProxy::new(system).await?;
    let fd = toh.borrow_i2c_dev_access().await?;
    let file = std::fs::File::from(std::os::fd::OwnedFd::from(fd));
    let mut bus = crate::i2cdev::DevBus::new(file);
    let result = f(&mut bus);
    toh.return_i2c_dev_access().await?;
    Ok(result)
}
