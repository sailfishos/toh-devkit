#!/bin/sh
# Build the template firmware and write it to dist/:
#   toh-template.uf2  for the Pico 2 (hold BOOTSEL, plug in, copy it over)
#   toh-template.bin  the flash image for the virtual TOH (the emulator)
set -eu
cd "$(dirname "$0")/.."
mkdir -p dist
# BOARD_REV=2 builds for REV 2 boards (INT through Q1 / Q2: GP19 high asserts); the default is REV 1
if [ "${BOARD_REV:-1}" = 2 ]; then cargo build --release --locked --features rev2; else cargo build --release --locked; fi
elf=target/thumbv8m.main-none-eabihf/release/toh-template-fw
python3 -I scripts/elf2uf2.py "$elf" dist/toh-template.uf2
python3 -I scripts/elf2bin.py "$elf" dist/toh-template.bin
