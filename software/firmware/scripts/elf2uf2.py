#!/usr/bin/env python3
"""Convert the firmware ELF into a UF2 that the RP2350 BOOTSEL drive accepts.

Reads the ELF32 program headers, takes every loadable segment that lives in
flash (XIP, 0x10000000..), lays them out in one image (gaps filled with 0xFF)
and writes 256-byte UF2 blocks tagged with the RP2350 ARM-secure family ID.
Standard library only; no picotool or objcopy needed.

    elf2uf2.py <input.elf> <output.uf2>
"""
import struct
import sys

FLASH_BASE = 0x10000000
FLASH_LIMIT = FLASH_BASE + 16 * 1024 * 1024
FAMILY_RP2350_ARM_S = 0xE48BFF59
UF2_MAGIC = (0x0A324655, 0x9E5D5157, 0x0AB16F30)
PAYLOAD = 256
PT_LOAD = 1
IMAGE_DEF_START = 0xFFFFDED3  # start marker of the RP2350 image definition block


def flash_image(path):
    data = open(path, "rb").read()
    if data[:4] != b"\x7fELF" or data[4] != 1:
        raise SystemExit(f"{path}: not a 32-bit ELF")
    (_, _, _, _, phoff, _, _, _, phentsize, phnum, _, _, _) = struct.unpack_from(
        "<HHIIIIIHHHHHH", data, 16
    )
    segments = []
    for index in range(phnum):
        p_type, p_offset, _, p_paddr, p_filesz, _, _, _ = struct.unpack_from(
            "<IIIIIIII", data, phoff + index * phentsize
        )
        if p_type == PT_LOAD and p_filesz and FLASH_BASE <= p_paddr < FLASH_LIMIT:
            segments.append((p_paddr, data[p_offset : p_offset + p_filesz]))
    if not segments:
        raise SystemExit(f"{path}: no flash segments")
    segments.sort()
    start = segments[0][0]
    end = max(address + len(chunk) for address, chunk in segments)
    image = bytearray(b"\xff" * (end - start))
    for address, chunk in segments:
        image[address - start : address - start + len(chunk)] = chunk
    return start, bytes(image)


def uf2_blocks(start, image):
    padded = image + b"\xff" * (-len(image) % PAYLOAD)
    total = len(padded) // PAYLOAD
    for number in range(total):
        chunk = padded[number * PAYLOAD : (number + 1) * PAYLOAD]
        header = struct.pack(
            "<IIIIIIII",
            UF2_MAGIC[0],
            UF2_MAGIC[1],
            0x00002000,  # family ID present
            start + number * PAYLOAD,
            PAYLOAD,
            number,
            total,
            FAMILY_RP2350_ARM_S,
        )
        yield header + chunk + b"\x00" * (476 - PAYLOAD) + struct.pack("<I", UF2_MAGIC[2])


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    start, image = flash_image(sys.argv[1])
    if start != FLASH_BASE:
        raise SystemExit(f"image starts at {start:#x}, expected {FLASH_BASE:#x}")
    marker = struct.pack("<I", IMAGE_DEF_START)
    if marker not in image[:4096]:
        print("warning: no image definition block in the first 4 KiB; "
              "the RP2350 boot ROM may not accept this image", file=sys.stderr)
    with open(sys.argv[2], "wb") as out:
        for block in uf2_blocks(start, image):
            out.write(block)
    print(f"{sys.argv[2]}: {len(image)} bytes of flash from {start:#x}")


if __name__ == "__main__":
    main()
