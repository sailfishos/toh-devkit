#!/bin/sh
# Build the template firmware and write it to dist/:
#   toh-template.uf2  for the Pico 2 (hold BOOTSEL, plug in, copy it over)
#   toh-template.bin  the flash image for the virtual TOH (the emulator)
set -eu
cd "$(dirname "$0")/.."
mkdir -p dist
# The default build is for REV 2 boards (INT through U8: GP19 high asserts). BOARD_REV=1 builds for
# the REV 1 test boards (INT through Q1: GP19 low asserts)
if [ "${BOARD_REV:-2}" = 1 ]; then cargo build --release --locked --features rev1; else cargo build --release --locked; fi
elf=target/thumbv8m.main-none-eabihf/release/toh-template-fw
python3 -I scripts/elf2uf2.py "$elf" dist/toh-template.uf2
python3 -I scripts/elf2bin.py "$elf" dist/toh-template.bin
