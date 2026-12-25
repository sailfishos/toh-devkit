# The Other Half devkit for the Jolla Phone

> **Alpha software and hardware.** This devkit is in an early stage. The firmware, service, app and board files will change, with improvements and fixes, to match the hardware as it is finally delivered. Expect breaking changes until then.
>
> THE SOFTWARE AND HARDWARE DESIGNS ARE PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE, THE HARDWARE OR THE USE OR OTHER DEALINGS IN THEM, INCLUDING DAMAGE TO YOUR PHONE. See [LICENSE](LICENSE).

The Jolla Phone (2026) takes add-ons on its back called The Other Half, or TOH. A TOH connects to the phone through a row of pogo pins, the TOH connector. This devkit is a development board for that connector, built around a Raspberry Pi Pico 2. It comes with a software template to start your own cover from: Pico 2 firmware, a phone service and a Sailfish OS app. A virtual cover runs the same firmware in an emulator, so you can start before the hardware arrives. Add your own electronics, and focus on what your Other Half does.

![The board with the Pico 2](board/output/with-pico2/renders/front.png)

> **Status (December 2026):** the production board is REV 2 ("REV 2" on its back). It fixes what the first test boards (REV 1) showed in bring-up: see [docs/HARDWARE.md](docs/HARDWARE.md), "What changed in REV 2". The firmware builds for REV 2 by default. The firmware, service and app run with the virtual cover, both on a computer and on the phone. They have also run on real hardware: an earlier test board with a Pico 2, on a Jolla Phone (2026). The phone identified it, and the app read the firmware and switched its LED. [docs/OPEN_ISSUES.md](docs/OPEN_ISSUES.md) lists what's being checked.

## What you get

You attach the board to the back of the phone with two M1.4 × 3 mm screws, which come in the kit. It connects through the phone's pogo pins. It has:
- a Raspberry Pi Pico 2, either soldered on or brought by you (there are two kit variants);
- the phone's 5 V, I²C bus and INT line, wired to the Pico;
- the TOH memory, the chip the phone reads to identify a cover;
- a button, an LED and a reset button;
- sockets for 16 GPIOs, two analogue inputs, power (3.3 V and VSYS) and SWD;
- a Qwiic connector on the phone's I²C bus, which two solder jumpers can hand over to the Pico.

The kit has no cover, but `board/mech/` has a 3D-printable one you can adapt. You need a micro-USB cable.

## The journey

There are three stages. They are the same whether you work with an AI coding agent (recommended) or by hand.

1. **Get set up.** Build the firmware and try it in the virtual cover on your computer. You don't need the kit for this. Then build the phone's packages, install them on your phone and see the virtual cover in the app. When the kit arrives, flash the Pico and attach the board to the phone. Write its TOH memory once from the phone, and check that the service talks to it.
2. **Prototype your idea.** Get a breadboard and parts, such as 3.3 V breakout boards and jumper wires. Plug them into the board's sockets. Then write the code for your cover in the firmware, the client, the service and the app. Try what you can in the virtual cover first, then on the board.
3. **Make it a board.** Turn the prototype into a PCB. You can change this board, or start one of your own from the circuit every TOH needs. Then order it.

Before you wire anything, read the short version of [docs/WARNINGS.md](docs/WARNINGS.md). It explains what can harm the phone.

What to know before you start, and before you plan a cover:
- **No soldering?** Take the kit with the Pico 2 fitted. Everything plugs into the sockets.
- **The pogo interface carries I²C, INT and power only.** There is no audio, USB data or radio. Connect such parts to the Pico, and let the Pico talk to the phone.
- **The phone's 5 V gives the cover at most 1 A** (JP2601). The cover can also feed the phone's charging input with 5–9 V, at most 1 A, but only while no USB charger is connected.
- **Events are polled.** The template's service asks the cover for events every 200 ms, and only while the phone is awake. It doesn't use INT yet, although Symbiosis 0.4.1 and later can deliver it. Whether a cover can wake a sleeping phone is still being checked.
- **Your own cover needs its own vendor and product IDs** if you sell it. JP2601 hands out vendor IDs through a pull request to its documentation ([software/README.md](software/README.md), "Making it your own cover").
- **Publishing your app:** an app that uses a TOH service can't go to the Jolla Store (Harbour) without changes, because it needs a system service and a sailjail permission. Publish it on OpenRepos or in a repository of your own.

## Requirements

**The phone:** a Jolla Phone (2026), the only phone with the TOH connector. Turn on developer mode and SSH (Settings → Developer tools). The template needs Symbiosis 0.2.2 or later; delivering INT to a cover's service needs 0.4.1 or later. It has been tested on Sailfish OS 5.2.

**Your computer:** Linux or macOS. On Windows, use WSL 2.
- [rustup](https://rustup.rs) and Python 3, for the firmware and the virtual cover. That's all you need before the kit arrives.
- [Docker](https://docs.docker.com/get-docker/), for the phone's packages. It builds the binaries and the RPMs, on Intel and ARM alike, Apple Silicon Macs included.
- No Sailfish SDK. The service is written in Rust and built as static binaries, and the app is QML only, so nothing needs Sailfish's own build tools. If your cover needs more, such as C++ in the app or code linked against the phone's own libraries, you'll need the [Sailfish SDK](https://docs.sailfishos.org/Tools/Sailfish_SDK/Installation/), which has its own requirements: Linux, Windows or an Intel Mac. It doesn't run on Apple Silicon.
- A micro-USB cable for flashing the Pico. Copying a `.uf2` onto it works from any computer, Windows included.
- To change the board: Docker again (`board/generator/build-docker.sh`, x86-64), or KiCad 10, Java 25 or later and Freerouting ([docs/HARDWARE.md](docs/HARDWARE.md), "Changing the board").

Tested so far: the firmware, the virtual cover and the phone packages on macOS (Apple Silicon) and on Linux (x86-64, in CI and on Ubuntu 24.04); the board generator on macOS, and in Docker on Ubuntu 24.04. Windows with WSL 2 hasn't been tried yet.

## Documentation

Start with one of these:
- **[docs/GETTING_STARTED.md](docs/GETTING_STARTED.md): with an AI coding agent (recommended).** You describe what you want. The agent builds, runs the virtual cover and writes the code. You do what only a person can: wiring, pressing buttons, attaching the board to the phone and running commands as root on the phone.
- **[docs/BY_HAND.md](docs/BY_HAND.md): without an agent.** Every step and command, with worked examples: a button-press counter, a sensor on the Pico's I²C, and a Qwiic sensor read by the phone.
- **[docs/WITHOUT_PICO.md](docs/WITHOUT_PICO.md): the kit without a Pico 2.** Solder one on, use a microcontroller of your own, or use none.

Reference:
- [docs/WARNINGS.md](docs/WARNINGS.md): what can harm the phone, and how to avoid it.
- [docs/HARDWARE.md](docs/HARDWARE.md): the board in detail. It covers the pinout, prototyping, every connector, the INT line, soldering the Pico, changing the board and designing your own.
- [software/README.md](software/README.md): how the firmware, service and app fit together, the protocol between them, and how to make it your own cover.
- [docs/ORDERING.md](docs/ORDERING.md): ordering boards from JLC.
- [docs/OPEN_ISSUES.md](docs/OPEN_ISSUES.md): bring-up checks and known limits.
- [board/mech/README.md](board/mech/README.md): the optional 3D-printable cover.
- For AI agents and tools: [AGENTS.md](AGENTS.md) and [board/board.json](board/board.json). AGENTS.md has to sit at the top of the repository, because that's where agents look for it; `CLAUDE.md` points Claude Code to it. board.json lists every pin, part and rule of the board.

## Words used here

- **TOH, "The Other Half", cover:** the hardware on the phone's back that the phone talks to through its pogo pins. The devkit board is one, and your project becomes one. Two other things share the word: the 3D-printed shell in `board/mech/` is "the printed cover", and the app's tile in the Sailfish OS app switcher is also called a "cover" (in `software/app/qml/cover/`).
- **TOH memory, U5:** the EEPROM the phone reads to identify a TOH. It holds the **JTOH descriptor**: IDs, names and power settings.
- **JP2601:** Jolla's specification for the TOH connector and protocol ([JP2601 documentation](https://docs.sailfishos.org/Develop/Hardware/JP2601-TOH/)).
- **Symbiosis:** the phone's system service that detects a TOH and reads its memory. It then lends its I²C bus to the TOH's own service.
- **Virtual cover:** the template firmware running in an RP2350 emulator, on your computer or the phone, in place of the board.
- **Bring-up:** the first tests of new boards, checking that each part works as designed.
- **`devel-su`:** runs a command as root on the phone. It asks for the root password.
- **sailjail:** the app sandboxing of Sailfish OS. An app gets only the permissions it declares.
- **Pogo tongue:** the narrow part of the board that touches the phone's pogo pins.
- **North, south, east, west:** directions on the board as seen from the back of the phone. North is the edge with the sockets; south is the pogo tongue.

## What's in this repository

- `software/`: the template firmware, service, app and virtual cover.
- `board/`: the hardware.
  - `toh_pico2_dev2.kicad_pro`: the KiCad 10 project. The file names keep the board's working name.
  - `output/`: gerbers, schematic PDF, BOMs, placement files and renders, for both kit variants.
  - `generator/`: the scripts that generate the KiCad project and the outputs.
  - `lib/`: the board's own KiCad symbols and footprints.
  - `mech/`: the optional 3D-printable cover.
  - `board.json`: the board described for tools and AI agents. It is generated, and its paths start from the repository root.
- `docs/`: the documentation above.
- `AGENTS.md`, `CLAUDE.md`: for AI coding agents.
- `LICENSES/`: the licence texts.

The other TOH designs and their 3D models are at [sailfishos/toh-designs](https://github.com/sailfishos/toh-designs). [Jolla's JP2601 documentation](https://docs.sailfishos.org/Develop/Hardware/JP2601-TOH/) describes the TOH interface itself. For questions and ideas, use the [Sailfish OS forum's TOH category](https://forum.sailfishos.org/c/toh/30).

## Licence

The board, the cover, the generator and the software are under BSD-3-Clause, Copyright (c) 2026 Jolla Mobile Ltd (`LICENSES/BSD-3-Clause.txt`). The other TOH designs and Symbiosis use the same licence.

The board's own footprints and symbols (`board/lib/`) are partly derived from KiCad's libraries. Those are CC-BY-SA 4.0, with an exception that lets you use them in a design under any licence. The board also refers to KiCad's 3D models. The Jolla logo on the back of the board is Jolla's trademark: remove it from a board of your own. The Qwiic logo beside J3 is SparkFun's artwork (`board/lib/vendor/`, see its README): SparkFun lets anyone print it on a board with a standard Qwiic connector, without royalties or attribution.

Third-party parts keep their own licences, listed in `LICENSES/THIRD-PARTY.txt`:
- the Rust crates the firmware and the phone binaries are built from;
- the vendored RP2350 emulator (`software/host/vendor`, MIT OR Apache-2.0);
- the RP2350 boot ROM (`software/host/roms/rp2350`, BSD-3-Clause, Raspberry Pi).

`software/scripts/third-party.sh` regenerates that file after a dependency change.
