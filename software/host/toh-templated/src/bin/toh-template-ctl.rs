//! Talk to a template TOH directly: the real one through the bus Symbiosis
//! lends (on a Jolla Phone, as root or as an allowed program), or the virtual
//! one (`--virtual toh-template.bin`, a build with feature `virtual-toh`).
//!
//!     toh-template-ctl [--virtual FIRMWARE.bin] [--bootrom ROM.bin] COMMAND
//!
//! Commands: memory (what the TOH memory U5 holds, and whether it's the
//! template's descriptor), info, read, led on|off, echo HEX, event CODE,
//! int on|off, status, ack, demo (virtual only: runs every command and checks
//! the button, INT and the phone's 5 V sense on the emulated board), and shell
//! (virtual only: type commands at a running virtual cover, press its button
//! and watch its LED and INT).
//!
//!     toh-template-ctl eeprom-image FILE [power-input]
//!
//! writes the template's JTOH descriptor (`toh_client::image`) to FILE (with
//! `power-input`, marked as feeding the phone's charging input, pogo pin 1), for
//! Symbiosis's `toh_writer` to write into U5. Needs no TOH.

use std::process::ExitCode;

use argh::FromArgs;
use toh_client::{Bus, Toh};

#[derive(FromArgs)]
/// Talk to a TOH running The Other Half devkit's template firmware.
struct Args {
    /// run the cover's firmware (a flash image) in the RP2350 emulator instead
    /// of using the phone's TOH
    #[argh(option)]
    r#virtual: Option<String>,
    /// RP2350 boot ROM for the emulator (default: the installed one,
    /// /usr/share/toh-templated/rp2350-bootrom.bin, else the source tree's)
    #[argh(option)]
    bootrom: Option<String>,
    /// command and its arguments
    #[argh(positional, greedy)]
    command: Vec<String>,
}

fn main() -> ExitCode {
    let args: Args = argh::from_env();
    let result = match &args.r#virtual {
        _ if args.command.first().map(String::as_str) == Some("eeprom-image") => {
            eeprom_image(&args.command)
        }
        Some(firmware) => run_virtual(firmware, args.bootrom.as_deref(), &args.command),
        None => run_real(&args.command),
    };
    match result {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            eprintln!("toh-template-ctl: {error}");
            ExitCode::FAILURE
        }
    }
}

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

/// `eeprom-image FILE`: the template's descriptor, for `toh_writer`.
fn eeprom_image(command: &[String]) -> Result<()> {
    let path = command.get(1).ok_or("eeprom-image FILE [power-input]")?;
    let mut image = toh_client::image::template();
    if command.get(2).map(String::as_str) == Some("power-input") {
        image = toh_client::image::build(&toh_client::image::Info {
            vendor_id: toh_client::VENDOR_ID,
            product_id: toh_client::PRODUCT_ID,
            serial: "0",
            vendor_name: toh_client::VENDOR_NAME,
            product_name: toh_client::PRODUCT_NAME,
            power_output: true,
            power_input: true,
        })
        .ok_or("descriptor too long")?;
    }
    std::fs::write(path, image)?;
    println!(
        "{path}: JTOH descriptor for {:04x}:{:04x} ({} bytes). Copy it to the phone and write it into U5 there with \
         devel-su toh_writer FILE (the phone package installs the template's as /usr/share/toh-templated/toh-template-eeprom.bin).",
        toh_client::VENDOR_ID,
        toh_client::PRODUCT_ID,
        toh_client::image::SIZE
    );
    Ok(())
}

#[cfg_attr(
    not(any(target_os = "linux", feature = "virtual-toh")),
    allow(dead_code)
)]
fn run_command<B: Bus>(toh: &mut Toh<B>, command: &[String]) -> Result<()> {
    let arg = |i: usize| command.get(i).map(String::as_str).ok_or("missing argument");
    match command.first().map(String::as_str) {
        Some("memory") => {
            let m = toh.memory()?;
            let d = toh_client::image::template();
            if m.iter().all(|&b| b == 0xFF) {
                println!("U5 is blank. On the phone, write it with: devel-su toh_writer /usr/share/toh-templated/toh-template-eeprom.bin");
            } else {
                println!(
                    "U5: magic {:?}, vendor {:04x} product {:04x}: {}",
                    String::from_utf8_lossy(&m[..4]),
                    u16::from_be_bytes([m[8], m[9]]),
                    u16::from_be_bytes([m[10], m[11]]),
                    if m == d { "the template's descriptor" } else { "not the template's descriptor (write it again with toh_writer)" }
                );
            }
        }
        Some("info") => println!("{:?}", toh.info()?),
        Some("read") => println!("{:?}", toh.read_inputs()?),
        Some("status") => {
            let s = toh.status()?;
            let state = match s.state {
                toh_client::STATE_IDLE | toh_client::STATE_READY => "idle".to_string(),
                toh_client::STATE_BUSY => "busy (a command is running)".to_string(),
                toh_client::STATE_ERROR => format!("the last command failed: {}", toh_client::error_name(s.error)),
                other => format!("unknown state {other}"),
            };
            let event = if s.event == 0 { "no event".to_string() } else { format!("event {} pending (ack clears it)", s.event) };
            println!("{state}; {event}");
        }
        Some("ack") => toh.ack_event()?,
        Some("led") => {
            let on = match arg(1)? {
                "on" => true,
                "off" => false,
                other => return Err(format!("led on|off, not {other}").into()),
            };
            println!("LED {}", if toh.set_led(on)? { "on" } else { "off" });
        }
        Some("echo") => {
            let hex = arg(1)?;
            let bytes = (0..hex.len())
                .step_by(2)
                .map(|i| u8::from_str_radix(&hex[i..(i + 2).min(hex.len())], 16))
                .collect::<std::result::Result<Vec<_>, _>>()?;
            println!("{:02x?}", toh.echo(&bytes)?);
        }
        Some("event") => toh.raise_event(arg(1)?.parse()?)?,
        Some("cmd") => {
            // any command by number, e.g. one of your own before the client has a method for it
            let code = u8::from_str_radix(arg(1)?.trim_start_matches("0x"), 16)?;
            let hex = command.get(2).map(String::as_str).unwrap_or("");
            let body = (0..hex.len())
                .step_by(2)
                .map(|i| u8::from_str_radix(&hex[i..(i + 2).min(hex.len())], 16))
                .collect::<std::result::Result<Vec<_>, _>>()?;
            println!("reply {:02x?}", toh.command(code, &body)?);
        }
        Some("int") => {
            let on = match arg(1)? {
                "on" => true,
                "off" => false,
                other => return Err(format!("int on|off, not {other}").into()),
            };
            println!("INT {}", if toh.enable_int(on)? { "enabled" } else { "disabled" });
        }
        _ => return Err("command: memory | info | read | status | ack | led on|off | echo HEX | event CODE | int on|off | cmd HEX [HEX]; with --virtual also demo | shell; or eeprom-image FILE [power-input]".into()),
    }
    Ok(())
}

#[cfg(feature = "virtual-toh")]
const INSTALLED_BOOTROM: &str = "/usr/share/toh-templated/rp2350-bootrom.bin";

#[cfg(feature = "virtual-toh")]
fn run_virtual(firmware: &str, bootrom: Option<&str>, command: &[String]) -> Result<()> {
    let flash = std::fs::read(firmware)?;
    // The phone's package installs the boot ROM; a desktop build finds the
    // source tree's copy itself (toh_virtual falls back to it).
    let installed = std::path::Path::new(INSTALLED_BOOTROM);
    let bootrom = bootrom.or_else(|| installed.exists().then_some(INSTALLED_BOOTROM));
    let rom = bootrom.map(std::fs::read).transpose()?;
    let cover = toh_virtual::VirtualToh::start(&flash, rom.as_deref())?;
    let mut toh = Toh::new(cover);
    match command.first().map(String::as_str) {
        Some("demo") => return demo(&mut toh),
        Some("shell") => return shell(&mut toh),
        _ => {}
    }
    run_command(&mut toh, command)
}

#[cfg(not(feature = "virtual-toh"))]
fn run_virtual(_: &str, _: Option<&str>, _: &[String]) -> Result<()> {
    Err("this build has no virtual TOH (build with --features virtual-toh)".into())
}

#[cfg(target_os = "linux")]
fn run_real(command: &[String]) -> Result<()> {
    let runtime = tokio::runtime::Runtime::new()?;
    runtime.block_on(async {
        let system = zbus::Connection::system().await?;
        toh_client::symbiosis::with_bus(&system, |bus| run_command(&mut Toh::new(bus), command))
            .await?
    })
}

#[cfg(not(target_os = "linux"))]
fn run_real(_: &[String]) -> Result<()> {
    Err("the real TOH bus exists on a Jolla Phone (Linux) only; use --virtual here".into())
}

/// An interactive virtual cover: the ctl commands, plus the board's own
/// inputs and outputs. One running cover, so state (events, INT permission,
/// the LED) carries over between commands.
#[cfg(feature = "virtual-toh")]
fn shell(toh: &mut Toh<toh_virtual::VirtualToh>) -> Result<()> {
    use std::io::{BufRead, Write};
    const HELP: &str = "The virtual cover's board:
  press            press and release the button SW1 (raises event 1)
  hold, release    hold the button down, let go
  5v on|off        the phone's 5 V on or off
  run MS           let the firmware run for MS milliseconds
  pins             show the LED and INT
  tmp102 C|off     a simulated TMP102 on the Pico's I2C1 (for BY_HAND's sensor example)
Commands to the firmware, as the phone sends them:
  info             firmware name and version
  read             button, phone 5 V, uptime, INT permission
  status           what the firmware is doing, and any pending event
  ack              clear the pending event
  led on|off       the LED D2
  int on|off       allow the cover to raise INT (or not)
  echo HEX         send bytes and get them back
  event CODE       raise an event as if the board had
  cmd HEX [HEX]    any command by number (hex), with an optional body: for commands of your own
  memory           what the TOH memory U5 holds
help, quit";
    println!("Virtual cover running. Type help for the commands, quit to stop.");
    let stdin = std::io::stdin();
    loop {
        print!("toh> ");
        std::io::stdout().flush()?;
        let mut line = String::new();
        if stdin.lock().read_line(&mut line)? == 0 {
            return Ok(());
        }
        let words: Vec<String> = line.split_whitespace().map(str::to_owned).collect();
        let result: Result<()> = match words.first().map(String::as_str) {
            None => continue,
            Some("quit" | "exit") => return Ok(()),
            Some("help" | "?") => {
                println!("{HELP}");
                continue;
            }
            Some("press") => {
                toh.bus_mut().set_button(true);
                toh.bus_mut().run_ms(50)?;
                toh.bus_mut().set_button(false);
                toh.bus_mut().run_ms(50)?;
                println!("button pressed and released (status shows the event)");
                Ok(())
            }
            Some("hold") => {
                toh.bus_mut().set_button(true);
                toh.bus_mut().run_ms(50).map_err(Into::into)
            }
            Some("release") => {
                toh.bus_mut().set_button(false);
                toh.bus_mut().run_ms(50).map_err(Into::into)
            }
            Some("5v") => {
                toh.bus_mut()
                    .set_phone_5v(words.get(1).map(String::as_str) != Some("off"));
                toh.bus_mut().run_ms(50).map_err(Into::into)
            }
            Some("run") => {
                let ms = words.get(1).and_then(|w| w.parse().ok()).unwrap_or(100);
                toh.bus_mut().run_ms(ms).map_err(Into::into)
            }
            Some("pins") => Ok(()),
            Some("tmp102") => {
                let value = words.get(1).map(String::as_str);
                match value.map(|v| (v, v.parse::<f64>())) {
                    Some((_, Ok(c))) => {
                        toh.bus_mut().set_tmp102(Some(c));
                        println!("simulated TMP102 at 0x48 on I2C1 (GP2 / GP3): {c} °C");
                        Ok(())
                    }
                    Some(("off", _)) | None => {
                        toh.bus_mut().set_tmp102(None);
                        println!("simulated TMP102 off");
                        Ok(())
                    }
                    Some(_) => Err("tmp102 CELSIUS|off".into()),
                }
            }
            Some(_) => run_command(toh, &words).map_err(|e| {
                if e.to_string().starts_with("command:") {
                    "unknown command: type help for the list".into()
                } else {
                    e
                }
            }),
        };
        if let Err(error) = result {
            println!("error: {error}");
        }
        let cover = toh.bus_mut();
        let _ = cover.run_ms(20); // let the firmware catch up before showing its pins
        let pulses = cover.take_int_pulses();
        println!(
            "     LED (D2) {}, INT {}{}",
            if cover.led() { "on" } else { "off" },
            if cover.int() { "raised" } else { "low" },
            if pulses > 0 {
                format!(" ({pulses} pulse{})", if pulses == 1 { "" } else { "s" })
            } else {
                String::new()
            }
        );
    }
}

/// Every command against the virtual cover, checked on its pins.
#[cfg(feature = "virtual-toh")]
fn demo(toh: &mut Toh<toh_virtual::VirtualToh>) -> Result<()> {
    fn check(ok: bool, what: &str) -> Result<()> {
        if ok {
            println!("ok   {what}");
            Ok(())
        } else {
            Err(format!("FAILED {what}").into())
        }
    }
    // The TOH memory (U5): blank on a new board, and the firmware leaves it
    // alone. On the phone, toh_writer writes the descriptor into it; here the
    // phone's side writes it the same way, page by page at 0x50.
    let d = toh_client::image::template();
    check(
        &d[..4] == b"JTOH",
        "the template's descriptor starts with JTOH",
    )?;
    check(
        toh.memory()?.iter().all(|&b| b == 0xFF),
        "U5 blank on a new board",
    )?;
    toh.bus_mut().run_ms(2000)?;
    check(
        toh.memory()?.iter().all(|&b| b == 0xFF),
        "the firmware leaves U5 alone",
    )?;
    for (page, chunk) in d.chunks(16).enumerate() {
        let mut out = vec![(page * 16) as u8];
        out.extend_from_slice(chunk);
        toh.bus_mut()
            .transfer(toh_client::MEMORY_ADDRESS, &out, 0)?;
    }
    check(
        toh.memory()? == d,
        "U5 written as toh_writer does: holds the template's descriptor",
    )?;
    toh.bus_mut().set_phone_5v(false);
    toh.bus_mut().run_ms(100)?;
    check(
        toh.memory().is_err(),
        "no phone 5 V: U5 unpowered, no answer",
    )?;
    toh.bus_mut().set_phone_5v(true);
    toh.bus_mut().run_ms(100)?;

    let info = toh.info()?;
    println!("     {info:?}");
    check(info.protocol == 2, "INFO: protocol 2")?;
    let inputs = toh.read_inputs()?;
    println!("     {inputs:?}");
    check(
        !inputs.button && inputs.phone_5v,
        "READ: button up, phone 5 V present",
    )?;
    check(
        toh.set_led(true)? && toh.bus_mut().led(),
        "LED on, and GP18 (D2) high",
    )?;
    check(
        !toh.set_led(false)? && !toh.bus_mut().led(),
        "LED off, and GP18 (D2) low",
    )?;
    check(
        toh.set_led(true)? && toh.led()?,
        "LED query (03, no body): on",
    )?;
    check(!toh.set_led(false)? && !toh.led()?, "LED query: off")?;
    check(toh.echo(b"hello TOH")? == b"hello TOH", "ECHO")?;
    check(
        matches!(toh.command(0x7F, &[]), Err(toh_client::Error::Rejected(1))),
        "unknown command rejected (error 1)",
    )?;

    // The button: an event. INT stays low (the spec's default) until the phone
    // allows the cover to use it; then the cover pulses INT once per event,
    // never holding it (the phone reads a held INT as the cover taken off).
    check(
        !toh.read_inputs()?.int_enabled,
        "READ: INT not enabled after reset",
    )?;
    check(
        !toh.bus_mut().int_pin_asserting() && !toh.bus_mut().int_pin_unsafe(),
        "GP19 not asserting INT after reset (REV 1: never driven high, it would back-feed U6 / U5)",
    )?;
    toh.bus_mut().take_int_pulses();
    toh.bus_mut().set_button(true);
    toh.bus_mut().run_ms(50)?;
    toh.bus_mut().set_button(false);
    toh.bus_mut().run_ms(50)?;
    check(
        toh.status()?.event == toh_client::event::BUTTON,
        "button press -> event 1",
    )?;
    check(
        toh.bus_mut().take_int_pulses() == 0 && !toh.bus_mut().int(),
        "INT stays low without the phone's permission",
    )?;
    check(
        toh.enable_int(true)? && toh.read_inputs()?.int_enabled,
        "INT enabled (command 06)",
    )?;
    toh.bus_mut().run_ms(50)?;
    check(
        toh.bus_mut().take_int_pulses() == 1 && !toh.bus_mut().int(),
        "one INT pulse for the pending event, then INT low again",
    )?;
    toh.bus_mut().run_ms(50)?;
    check(
        toh.bus_mut().take_int_pulses() == 0,
        "no second pulse for the same event",
    )?;
    toh.raise_event(0x42)?;
    toh.bus_mut().run_ms(50)?;
    check(
        toh.bus_mut().take_int_pulses() == 1,
        "a new event (replacing the first): one more pulse",
    )?;
    toh.ack_event()?;
    toh.bus_mut().run_ms(50)?;
    check(
        toh.status()?.event == 0 && toh.bus_mut().take_int_pulses() == 0 && !toh.bus_mut().int(),
        "ack clears the event, no pulse",
    )?;

    // Without the phone's 5 V the cover keeps INT low, event or not.
    toh.bus_mut().set_phone_5v(false);
    toh.raise_event(0x42)?;
    toh.bus_mut().run_ms(50)?;
    check(
        toh.status()?.event == 0x42 && toh.bus_mut().take_int_pulses() == 0 && !toh.bus_mut().int(),
        "no phone 5 V: event kept, INT stays low",
    )?;
    check(
        !toh.bus_mut().int_pin_asserting() && !toh.bus_mut().int_pin_unsafe(),
        "no phone 5 V: GP19 not asserting INT",
    )?;
    toh.bus_mut().set_phone_5v(true);
    toh.bus_mut().run_ms(50)?;
    check(
        toh.bus_mut().take_int_pulses() == 1 && !toh.bus_mut().int(),
        "phone 5 V back: one pulse for the pending event",
    )?;
    check(!toh.enable_int(false)?, "INT disabled")?;
    toh.raise_event(0x43)?;
    toh.bus_mut().run_ms(50)?;
    check(
        toh.bus_mut().take_int_pulses() == 0 && !toh.bus_mut().int(),
        "disabled: INT low, event still pending",
    )?;
    toh.ack_event()?;
    check(
        !toh.read_inputs()?.button,
        "READ after the press: button up",
    )?;
    println!("demo passed");
    Ok(())
}
