#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Restore the donor's 1 KiB of internal FDT slack in the zram control image."""

import argparse
import hashlib
import runpy
import struct
import subprocess
from pathlib import Path


BASE_SHA256 = "afec2786688e47e782578a47248a76969dfa0b466089dbcb1664632a19b91369"
FDT_HEADER = struct.Struct(">10I")
FDT_SLACK = 1024
PACKER = runpy.run_path(str(Path(__file__).with_name("addison-diagnostic-bootimg.py")))


def restore_padding(base):
    require = PACKER["require"]
    run = PACKER["run"]
    require(hashlib.sha256(base).hexdigest() == BASE_SHA256,
            "input must match the hardware-tested zram control")
    header, sections = PACKER["unpack"](base)
    original = run("lz4", "-qdc", data=sections[-1])
    result = bytearray(original)
    table_header = PACKER["QCDT_HEADER"]
    table_entry = PACKER["QCDT_ENTRY"]
    board_count = len(PACKER["BOARD_IDS"])
    require(table_header.unpack_from(original) == (b"QCDT", 2, board_count), "unexpected QCDT table")
    for index in range(board_count):
        entry = table_header.size + index * table_entry.size
        _, _, _, _, offset, slot_size = table_entry.unpack_from(original, entry)
        fdt = FDT_HEADER.unpack_from(original, offset)
        magic, size, _, strings_offset, _, _, _, _, strings_size, _ = fdt
        require(magic == 0xD00DFEED and size == strings_offset + strings_size
                and size + FDT_SLACK <= slot_size, f"unexpected FDT layout in slot {index}")
        require(not any(original[offset + size:offset + size + FDT_SLACK]),
                f"nonzero QCDT padding in slot {index}")
        struct.pack_into(">I", result, offset + 4, size + FDT_SLACK)

    compressed = run("lz4", "-q", "-9", "-B7", "-c", data=result)
    require(compressed[:7] == sections[-1][:7] and run("lz4", "-qdc", data=compressed) == result,
            "restored QCDT did not round trip with the original LZ4 frame descriptor")
    sections[-1] = compressed
    updated = list(header)
    updated[9] = len(compressed)
    updated[-2] = PACKER["image_id"](sections)
    boot_header = PACKER["BOOT_HEADER"]
    boot_page = boot_header.pack(*updated) + base[boot_header.size:PACKER["PAGE_SIZE"]]
    image = boot_page + b"".join(map(PACKER["pad"], sections))
    require(PACKER["unpack"](image) == (tuple(updated), sections), "boot image did not round trip")
    return image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="compare instead of writing")
    parser.add_argument("baseline", type=Path)
    parser.add_argument("image", type=Path)
    args = parser.parse_args()
    try:
        image = restore_padding(args.baseline.read_bytes())
        if args.verify:
            if args.image.read_bytes() != image:
                raise ValueError("image differs from the FDT padding control")
        else:
            args.image.write_bytes(image)
    except (OSError, ValueError, struct.error, subprocess.CalledProcessError) as error:
        parser.exit(1, f"addison DT padding control: {error}\n")
    print(f"Image {len(image)} bytes, SHA-256 {hashlib.sha256(image).hexdigest()}")


if __name__ == "__main__":
    main()
