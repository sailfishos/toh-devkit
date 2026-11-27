#!/usr/bin/env python3
"""Write the firmware ELF's flash contents as a flat binary starting at
0x10000000, the image the RP2350 emulator (the virtual TOH) loads.

    elf2bin.py <input.elf> <output.bin>
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from elf2uf2 import FLASH_BASE, flash_image  # noqa: E402

start, image = flash_image(sys.argv[1])
if start != FLASH_BASE:
    raise SystemExit(f"image starts at {start:#x}, not at the start of flash")
open(sys.argv[2], "wb").write(image)
print(f"{sys.argv[2]}: {len(image)} bytes")
