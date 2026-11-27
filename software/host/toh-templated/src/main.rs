//! toh-templated: The Other Half devkit's template service.
//!
//! Apps talk to it on the system bus (`org.sailfishos.TohTemplate1`); it talks
//! to the cover. On a Jolla Phone with the cover attached that is the real TOH,
//! on the I2C bus Symbiosis lends (Symbiosis starts this service from the
//! cover's config, `/usr/share/tohd-1/tohs/0000/0001/10-template.yaml`). In a
//! development build (feature `virtual-toh`) an app can switch it to a virtual
//! TOH instead: the cover's firmware in an RP2350 emulator, no hardware needed.
//!
//! The service also watches the cover for events (the template: its button)
//! and passes each one on as the `Event` signal.
//!
//! Rename the bus name, the identity and the methods for your own cover.

use std::sync::Arc;
use std::time::Duration;

use argh::FromArgs;
use toh_client::{Bus, Toh};
use tokio::sync::Mutex;
use zbus::{fdo, interface, Connection, ConnectionBuilder, SignalContext};

const BUS_NAME: &str = "org.sailfishos.TohTemplate1";
const OBJECT_PATH: &str = "/org/sailfishos/TohTemplate1";
/// The cover this service is for (the template firmware's descriptor): see
/// `toh_client::VENDOR_ID` / `PRODUCT_ID`.
#[cfg_attr(not(target_os = "linux"), allow(dead_code))]
const IDENTITY: (u16, u16) = (toh_client::VENDOR_ID, toh_client::PRODUCT_ID);

#[derive(FromArgs)]
/// The Other Half devkit's template service.
struct Arguments {
    /// use the session bus instead of the system bus (desktop testing)
    #[argh(switch)]
    session: bool,
    /// start with the virtual TOH running (development builds with feature
    /// `virtual-toh` only)
    #[argh(switch)]
    r#virtual: bool,
    /// the firmware flash image the virtual TOH runs (`StartVirtual` takes no
    /// path: what runs is the service's configuration, not the caller's choice)
    #[argh(option, default = "String::from(DEFAULT_FIRMWARE)")]
    firmware: String,
    /// how often to check the cover for events, in milliseconds
    #[argh(option, default = "200")]
    event_interval: u64,
    /// the RP2350 boot ROM for the virtual TOH (if missing: the one pinned at
    /// build time, which exists on the build machine only)
    #[argh(option, default = "String::from(DEFAULT_BOOTROM)")]
    bootrom: String,
}

/// Where the development package installs the boot ROM and the template firmware.
const DEFAULT_BOOTROM: &str = "/usr/share/toh-templated/rp2350-bootrom.bin";
const DEFAULT_FIRMWARE: &str = "/usr/share/toh-templated/toh-template.bin";

fn failed(error: impl std::fmt::Display) -> fdo::Error {
    fdo::Error::Failed(error.to_string())
}

/// Where the cover is.
enum Backend {
    /// Nothing yet: the real TOH is borrowed from Symbiosis on first use.
    None,
    /// The real TOH, on the bus Symbiosis lent us (kept: Symbiosis refuses a
    /// second borrow from the same process).
    #[cfg(target_os = "linux")]
    Real(Held),
    /// The cover's firmware in the RP2350 emulator.
    #[cfg(feature = "virtual-toh")]
    Virtual(Box<toh_virtual::VirtualToh>),
}

#[cfg(target_os = "linux")]
struct Held {
    toh: toh_client::symbiosis::TohProxy<'static>,
    bus: toh_client::i2cdev::DevBus,
    bus_errors: u32,
}

struct State {
    backend: Backend,
    next_id: u8,
}

struct Core {
    /// The system bus, where Symbiosis is (also when we serve on the session bus).
    #[cfg_attr(not(target_os = "linux"), allow(dead_code))]
    system: Option<Connection>,
    #[cfg_attr(not(feature = "virtual-toh"), allow(dead_code))]
    bootrom: String,
    #[cfg_attr(not(feature = "virtual-toh"), allow(dead_code))]
    firmware: String,
    state: Mutex<State>,
}

impl Core {
    #[cfg(target_os = "linux")]
    async fn borrow_real(&self) -> fdo::Result<Held> {
        use std::os::fd::OwnedFd;
        let system = self
            .system
            .as_ref()
            .ok_or_else(|| failed("no system bus: no real TOH"))?;
        let toh = toh_client::symbiosis::TohProxy::new(system)
            .await
            .map_err(failed)?;
        let identity = (
            toh.vendor_id().await.map_err(failed)?,
            toh.product_id().await.map_err(failed)?,
        );
        if identity != IDENTITY {
            return Err(failed(format!(
                "the attached TOH is {:04x}:{:04x}, not this service's",
                identity.0, identity.1
            )));
        }
        let fd: OwnedFd = toh.borrow_i2c_dev_access().await.map_err(failed)?.into();
        println!("borrowed the TOH bus from Symbiosis");
        Ok(Held {
            toh,
            bus: toh_client::i2cdev::DevBus::new(std::fs::File::from(fd)),
            bus_errors: 0,
        })
    }

    #[cfg(target_os = "linux")]
    async fn release(held: Held) {
        let Held { toh, bus, .. } = held;
        drop(bus);
        if let Err(error) = toh.return_i2c_dev_access().await {
            eprintln!("could not return the TOH bus: {error}");
        }
    }

    /// Run `operation` on the cover, whichever it is.
    #[cfg_attr(
        not(any(target_os = "linux", feature = "virtual-toh")),
        allow(unused_variables, unused_assignments, unreachable_code)
    )]
    async fn with_toh<T: Send>(
        &self,
        operation: impl FnOnce(&mut Toh<&mut dyn Bus>) -> Result<T, toh_client::Error> + Send,
    ) -> fdo::Result<T> {
        let mut guard = self.state.lock().await;
        let state = &mut *guard;
        #[cfg(target_os = "linux")]
        if matches!(state.backend, Backend::None) {
            state.backend = Backend::Real(self.borrow_real().await?);
        }
        let next_id = state.next_id;
        let (result, next_id) = tokio::task::block_in_place(|| {
            let bus: &mut dyn Bus = match &mut state.backend {
                Backend::None => {
                    return (
                        Err(toh_client::Error::Bus(std::io::Error::other("no TOH"))),
                        next_id,
                    )
                }
                #[cfg(target_os = "linux")]
                Backend::Real(held) => &mut held.bus,
                #[cfg(feature = "virtual-toh")]
                Backend::Virtual(cover) => cover.as_mut(),
            };
            let mut toh = Toh::new(bus);
            toh.set_next_id(next_id);
            let result = operation(&mut toh);
            (result, toh.next_id())
        });
        state.next_id = next_id;
        #[cfg(target_os = "linux")]
        if let Backend::Real(held) = &mut state.backend {
            match &result {
                Err(toh_client::Error::Bus(_)) => held.bus_errors += 1,
                _ => held.bus_errors = 0,
            }
            if held.bus_errors >= 3 {
                eprintln!("repeated I2C errors: borrowing the bus again next time");
                if let Backend::Real(held) = std::mem::replace(&mut state.backend, Backend::None) {
                    Self::release(held).await;
                }
            }
        }
        result.map_err(failed)
    }

    async fn is_virtual(&self) -> bool {
        #[cfg(feature = "virtual-toh")]
        if matches!(self.state.lock().await.backend, Backend::Virtual(_)) {
            return true;
        }
        false
    }
}

struct Service {
    core: Arc<Core>,
}

#[interface(name = "org.sailfishos.TohTemplate1")]
impl Service {
    /// (protocol version, firmware name, firmware major, firmware minor)
    async fn info(&self) -> fdo::Result<(u8, String, u8, u8)> {
        let info = self.core.with_toh(|toh| toh.info()).await?;
        Ok((
            info.protocol,
            info.firmware,
            info.firmware_version.0,
            info.firmware_version.1,
        ))
    }

    /// (button pressed, phone 5 V present, cover uptime in ms)
    async fn read_inputs(&self) -> fdo::Result<(bool, bool, u32)> {
        let inputs = self.core.with_toh(|toh| toh.read_inputs()).await?;
        Ok((inputs.button, inputs.phone_5v, inputs.uptime_ms))
    }

    /// The cover's LED state now.
    async fn led(&self) -> fdo::Result<bool> {
        self.core.with_toh(|toh| toh.led()).await
    }

    /// Switch the cover's LED; returns its state.
    async fn set_led(&self, on: bool) -> fdo::Result<bool> {
        self.core.with_toh(move |toh| toh.set_led(on)).await
    }

    async fn echo(&self, data: Vec<u8>) -> fdo::Result<Vec<u8>> {
        self.core.with_toh(move |toh| toh.echo(&data)).await
    }

    /// Development builds: any command, for your own firmware's commands before
    /// they get methods. Not in release builds: it would let any caller send any
    /// command, e.g. EVENT (05) to fake a press of the cover's button.
    async fn command(&self, command: u8, body: Vec<u8>) -> fdo::Result<Vec<u8>> {
        #[cfg(feature = "virtual-toh")]
        return self
            .core
            .with_toh(move |toh| toh.command(command, &body))
            .await;
        #[cfg(not(feature = "virtual-toh"))]
        {
            let _ = (command, body);
            Err(fdo::Error::NotSupported(
                "not a development build: use the cover's own methods".into(),
            ))
        }
    }

    /// Whether the service talks to a virtual TOH (development builds).
    #[zbus(property, name = "Virtual")]
    async fn is_virtual(&self) -> bool {
        self.core.is_virtual().await
    }

    /// Something happened on the cover (the template: 1, its button).
    #[zbus(signal)]
    async fn event(ctxt: &SignalContext<'_>, code: u8) -> zbus::Result<()>;

    /// Development builds: run the cover's firmware in the emulator instead of
    /// using the real TOH. Which firmware is the service's `--firmware` (set
    /// by the development package), never the caller's choice.
    async fn start_virtual(&self) -> fdo::Result<()> {
        #[cfg(feature = "virtual-toh")]
        {
            let firmware = &self.core.firmware;
            let flash = std::fs::read(firmware).map_err(failed)?;
            let rom = std::fs::read(&self.core.bootrom).ok();
            let cover = tokio::task::block_in_place(|| {
                toh_virtual::VirtualToh::start(&flash, rom.as_deref())
            })
            .map_err(failed)?;
            let mut state = self.core.state.lock().await;
            #[cfg(target_os = "linux")]
            if let Backend::Real(held) = std::mem::replace(&mut state.backend, Backend::None) {
                Core::release(held).await;
            }
            state.backend = Backend::Virtual(Box::new(cover));
            println!("virtual TOH started: {firmware}");
            Ok(())
        }
        #[cfg(not(feature = "virtual-toh"))]
        Err(fdo::Error::NotSupported(
            "not a development build: no virtual TOH".into(),
        ))
    }

    /// Development builds: back to the real TOH.
    async fn stop_virtual(&self) -> fdo::Result<()> {
        let mut state = self.core.state.lock().await;
        #[cfg(feature = "virtual-toh")]
        if matches!(state.backend, Backend::Virtual(_)) {
            state.backend = Backend::None;
            println!("virtual TOH stopped");
        }
        let _ = &mut state;
        Ok(())
    }

    /// Development builds: press (true) or release (false) the virtual cover's button.
    async fn set_virtual_button(&self, down: bool) -> fdo::Result<()> {
        #[cfg(feature = "virtual-toh")]
        if let Backend::Virtual(cover) = &mut self.core.state.lock().await.backend {
            cover.set_button(down);
            tokio::task::block_in_place(|| cover.run_ms(30)).map_err(failed)?;
            return Ok(());
        }
        Err(fdo::Error::NotSupported(format!(
            "no virtual TOH running (button {down})"
        )))
    }
}

/// Watch the cover for events: pass each on as a signal, then clear it.
async fn watch_events(core: Arc<Core>, connection: Connection, interval: Duration) {
    let Ok(iface) = connection
        .object_server()
        .interface::<_, Service>(OBJECT_PATH)
        .await
    else {
        return;
    };
    // The JP2601 spec: a TOH raises INT only once the phone allows it. This
    // service is the phone's side, so it allows it, on every poll: a cover
    // swapped between two polls has a freshly reset Pico that forgot the
    // permission, and nothing else would tell us. It doesn't wait for INT
    // itself; it polls.
    loop {
        tokio::time::sleep(interval).await;
        if !core.is_virtual().await && cfg!(not(target_os = "linux")) {
            continue; // nothing to watch here
        }
        let event = core
            .with_toh(|toh| {
                // A cover of your own may not implement the template's INT
                // permission (06): carry on polling all the same.
                match toh.enable_int(true) {
                    Ok(_) | Err(toh_client::Error::Rejected(_)) => {}
                    Err(e) => return Err(e),
                }
                let status = toh.status()?;
                if status.event != 0 {
                    toh.ack_event()?;
                }
                Ok(status.event)
            })
            .await;
        if let Ok(code @ 1..=255) = event {
            println!("cover event {code}");
            let _ = Service::event(iface.signal_context(), code).await;
        }
    }
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let arguments: Arguments = argh::from_env();
    let system = Connection::system().await.ok();
    let core = Arc::new(Core {
        system,
        bootrom: arguments.bootrom,
        firmware: arguments.firmware,
        state: Mutex::new(State {
            backend: Backend::None,
            next_id: 1,
        }),
    });
    let service = Service { core: core.clone() };
    if arguments.r#virtual {
        service.start_virtual().await?;
    }
    let builder = if arguments.session {
        ConnectionBuilder::session()?
    } else {
        ConnectionBuilder::system()?
    };
    let connection = builder
        .name(BUS_NAME)?
        .serve_at(OBJECT_PATH, service)?
        .build()
        .await?;
    println!(
        "toh-templated: {BUS_NAME} ready{}",
        if core.is_virtual().await {
            " (virtual TOH)"
        } else {
            ""
        }
    );
    tokio::spawn(watch_events(
        core.clone(),
        connection.clone(),
        Duration::from_millis(arguments.event_interval),
    ));

    let mut terminate = tokio::signal::unix::signal(tokio::signal::unix::SignalKind::terminate())?;
    tokio::select! {
        _ = terminate.recv() => println!("terminated"),
        _ = tokio::signal::ctrl_c() => println!("interrupted"),
    }
    #[cfg(target_os = "linux")]
    if let Backend::Real(held) =
        std::mem::replace(&mut core.state.lock().await.backend, Backend::None)
    {
        Core::release(held).await;
    }
    Ok(())
}
