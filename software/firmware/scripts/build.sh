#!/bin/sh
# Build the template firmware and write it to dist/:
#   toh-template.uf2  for the Pico 2 (hold BOOTSEL, plug in, copy it over)
#   toh-template.bin  the flash image for the virtual TOH (the emulator)
set -eu
cd "$(dirname "$0")/.."
mkdir -p dist
cargo build --release --locked
elf=target/thumbv8m.main-none-eabihf/release/toh-template-fw
python3 -I scripts/elf2uf2.py "$elf" dist/toh-template.uf2
python3 -I scripts/elf2bin.py "$elf" dist/toh-template.bin
