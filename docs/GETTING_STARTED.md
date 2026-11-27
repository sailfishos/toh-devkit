# Getting started with The Other Half devkit

The recommended way to work with the devkit is with an AI coding agent, and the repository is written for one:
- `AGENTS.md` tells an agent how the board, the firmware, the service and the app fit together, and what must never happen to the phone.
- `board/board.json` gives it every pin.

You say what you want. The agent builds, runs, writes the code and checks it in the virtual cover, the emulator that runs the firmware in place of the board. You do what only a person can: buy and wire parts, press buttons, attach the board to the phone, run commands as root on your phone, and decide.

Prefer to do every step yourself? [BY_HAND.md](BY_HAND.md) is the same journey without an agent, command by command. You can switch between the two at any point.

The journey has three stages:
1. **Get set up:** your first firmware build, your first deployment to the phone, then the board.
2. **Prototype your idea:** get a breadboard and parts, wire them to the board's sockets, and let the agent write the code.
3. **Make it a board:** turn the prototype into a PCB of your own.

## What you need

- An AI coding agent that works in your terminal and reads `AGENTS.md`. Claude Code is one example; `CLAUDE.md` points it to `AGENTS.md`.
- A computer running Linux or macOS. On Windows, use WSL 2. The agent will ask for rustup, Python 3, and Docker for the phone's packages, or install them with your OK.
- A **Jolla Phone (2026)** with developer mode and SSH turned on. To let the agent copy files to it without your password, run `ssh-copy-id defaultuser@<phone>` once yourself. In developer mode the SSH password is also the root password. Don't give it to the agent.
- The kit, when it arrives. It includes the two M1.4 × 3 mm screws. You need a small screwdriver and a micro-USB cable. If your board has no Raspberry Pi Pico 2 on it, see [WITHOUT_PICO.md](WITHOUT_PICO.md) first.

Read the short version at the top of [WARNINGS.md](WARNINGS.md) yourself, once. Use it to check what the agent does.

## Stage 1: get set up

### Your first firmware build (no kit needed)

Clone this repository: on its GitHub page, **Code** gives the address to use with `git clone`. Then start your agent in the repository's top folder. With Claude Code, that's `cd toh-devkit` and then `claude`. A conversation keeps its context: to come back to it later, run `claude --continue` (or `claude --resume` to pick an older one). The agent asks before it runs commands, such as builds, Docker and `scp` to your phone; read what it wants to run, and allow it. Then ask:

> *Read AGENTS.md. Build the firmware and run the virtual cover's demo.*

It runs `software/firmware/scripts/build.sh`, then the demo. The demo should end with `demo passed`. The first build downloads the Rust version the firmware is pinned to, a few hundred MB, so it takes a few minutes.

Then play with the virtual cover yourself, in your own terminal. Ask the agent for the shell command (it's `cargo run … --virtual … shell` in `software/host`). Then type `press`, `status`, `led on` or `help`.

### Your first phone deployment (no kit needed)

This step needs Docker on your computer (on Linux, usable without sudo), and the SSH key on your phone (`ssh-copy-id`, under "What you need"): do that first, or the agent can't copy anything.

> *Build the phone packages, copy them to my phone (its address is …) and tell me what to run there.*

Put your phone's address in place of the "…". The agent builds the RPMs and copies them over. The first build downloads about 1.4 GB of Docker images. Installing needs root on the phone, so **you** run the `devel-su` commands it gives you. Don't give the agent your phone's root password.

On the phone, open **TOH template**, pull down and choose **Use a virtual cover**. Press the virtual button, and the app shows the event.

Try a first change the same way: *"Make the button count presses and show the count in the app."* The agent changes all four layers: firmware, client, service and app. It checks the change in the virtual cover and rebuilds the packages; if it doesn't, ask it to. You reinstall them on the phone, then close and reopen the app.

### When the kit arrives

These steps are physical, so they're yours. The agent tells you what's next and checks the results. If you skipped the phone deployment above, do it first, because the image for the TOH memory comes with the service package.

1. **Flash the Pico.** Ask: *"Tell me how to flash the firmware."* Plug the Pico into your computer over USB, before you attach the board to the phone. Hold the Pico's BOOTSEL button, tap RESET (SW2), let go of BOOTSEL, and copy the `.uf2` onto the `RP2350` drive that appears (on Linux, under `/media/$USER/`). The agent can read the Pico's USB serial log to confirm it started.
2. **Attach the board** to the phone with the kit's two screws ([BY_HAND.md](BY_HAND.md), "Fit the board").
3. **Write the TOH memory, once.** The TOH memory is the chip the phone reads to identify a cover, and the board comes with it blank. On the phone, as root:

   ```sh
   devel-su pkcon install symbiosis-tools
   devel-su toh_writer /usr/share/toh-templated/toh-template-eeprom.bin
   ```

   `toh_writer` overwrites the memory of whatever cover is attached, so run it only with your devkit board on the phone.

   Then shut the phone down (a full shutdown, not suspend) and switch it on again. The phone reads the memory only as it starts up or when a board is attached, so removing the board and attaching it again works too.
4. **Check it works.** Ask: *"Check the service talks to the board."* The agent can run the check over SSH itself, since it needs no root. The app then shows the firmware, and the button and LED work for real.

## Stage 2: prototype your idea

### Get the parts

Describe your idea and ask what to buy:

> *I want a cover that measures temperature and humidity and shows it on the phone. What should I get, and how do I wire it to the board?*

Expect the agent to suggest parts that work at 3.3 V and stay within the power budget, and to give a wiring plan by the labels printed on the board next to each socket (`GP2`, `3V3`, `GND`…), taken from `board/board.json`.

The basics for any prototype ([HARDWARE.md](HARDWARE.md), "Prototyping: what to get and how to wire it"):
- a half-size breadboard and male-to-male jumper wires. The board's sockets are female 2.54 mm headers, so male pins go directly into them;
- 2.54 mm male pin headers, for breakout boards that come without them;
- breakout boards for your sensors or radio, at 3.3 V;
- for Qwiic parts, one of two cables. J3 is the board's Qwiic connector, on the phone's bus:
  - if the Pico reads the Qwiic part, a Qwiic-to-jumper cable to the sockets marked `GP2` / `GP3` (the Pico's own I²C1);
  - if the phone reads it, a Qwiic cable into J3;
- a few LEDs with 330 Ω–1 kΩ resistors, and a couple of tactile buttons;
- a few 4.7 kΩ resistors for pull-ups on the Pico's own I²C;
- a multimeter.

### Wire it up

Remove the board from the phone and unplug it from the computer while you wire. Follow the agent's plan, then ask it to go through the wiring with you: *"Check my wiring: I've put the sensor's SDA on GP2 …"*.

- Power comes from the three-pin socket marked `3V3 GND VSYS`.
- Signals come from the long row of sockets marked `GP0`…`GP15`, and from `GP26` / `GP27`, south of the Pico.
- The `SDA` / `SCL` printed south of the Pico, next to `INT`, are the phone's bus: your parts never go there.

### Let the agent write the code

> *Read the sensor once a second and show the values in the app.*

Expect the agent to:
1. say which rules in [WARNINGS.md](WARNINGS.md) apply to your wiring;
2. change the firmware, `toh-client`, the service and the app together;
3. test what it can in the virtual cover, and say what only the board can show. The virtual cover has a simulated TMP102 for the sensor example, and nothing else of yours;
4. rebuild the firmware and the phone packages.

You then flash the Pico, reinstall the packages and try it on the phone.

Check, each time:
- **Did the agent change the pin or I²C set-up in `software/firmware/src/main.rs`?** The phone-safety code is in that file. If it did, ask it to explain the change against [WARNINGS.md](WARNINGS.md).
- **Does a new I²C address appear on the phone's bus?** It must be listed under `devices:` in the TOH config, and stay off 0x50–0x57 (the TOH memory) and 0x58 (the template).
- **Does it say where a claim comes from?** "The demo shows…" and "the board will…" are different things; ask.

## Stage 3: make it a board

When the breadboard prototype works, turn it into a PCB: the parts on a board of your own instead of wires. There are two ways.

- **Change this board.** The KiCad project is generated from `board/generator/`: `design.py` holds the parts and nets, and `gen_pcb.py` the layout. Ask: *"Add the sensor and its parts to the board, wired as on my breadboard."* The board has no spare prototyping area, so expect things to move or the board to grow. The agent edits the generator, runs it, and checks ERC and DRC. [HARDWARE.md](HARDWARE.md), "Changing the board", has the details: it needs KiCad 10, Java and Freerouting, and a full build lays the board out again, which overwrites edits made by hand in KiCad.
- **Start a board of your own** in KiCad, from the phone-side circuit every TOH needs ([HARDWARE.md](HARDWARE.md), "Designing your own TOH board"). The agent helps with the schematic and the checks.

Before you order:
- Look at the board yourself in KiCad, and have someone who knows PCBs look too. The agent's checks catch rule violations, not every design mistake.
- Check [WARNINGS.md](WARNINGS.md) once more against the new circuit.
- Give the cover its own vendor and product IDs and names ([software/README.md](../software/README.md), "Making it your own cover").
- Order a small first run. [ORDERING.md](ORDERING.md) walks through JLC's order form.

When your boards arrive, it's stage 1 again with your own board: flash, attach, write its TOH memory, check.

## When to switch to BY_HAND.md

- You want to understand each command, or the agent is stuck.
- You need the exact steps for something the agent hasn't done before. [BY_HAND.md](BY_HAND.md) has the full commands for every step, the reinstall loop, renaming the cover and the worked examples.

Either way, [OPEN_ISSUES.md](OPEN_ISSUES.md) lists what's being checked as the first boards are tested for the first time. [software/README.md](../software/README.md) and [HARDWARE.md](HARDWARE.md) are the references you and the agent share.
