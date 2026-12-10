#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Append the zram control parameter to the hardware-tested diagnostic image."""

import argparse
import hashlib
from pathlib import Path


BASE_SHA256 = "b230b07279034f09fb671d66866a7e49957be17dc8ee4bcf56a58234b545252e"
CMDLINE_START = 64
CMDLINE_SIZE = 512
ZRAM_OPTION = b" zram.num_devices=0"


def append_zram_option(base):
    if hashlib.sha256(base).hexdigest() != BASE_SHA256:
        raise ValueError("input must match the hardware-tested diagnostic image")
    end = CMDLINE_START + CMDLINE_SIZE
    cmdline, padding = base[CMDLINE_START:end].split(b"\0", 1)
    updated = cmdline + ZRAM_OPTION
    if any(padding) or len(updated) >= CMDLINE_SIZE:
        raise ValueError("legacy command line lacks zero padding for the parameter")
    return base[:CMDLINE_START] + updated.ljust(CMDLINE_SIZE, b"\0") + base[end:]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="compare instead of writing")
    parser.add_argument("baseline", type=Path)
    parser.add_argument("image", type=Path)
    args = parser.parse_args()
    try:
        image = append_zram_option(args.baseline.read_bytes())
        if args.verify:
            if args.image.read_bytes() != image:
                raise ValueError("image differs from the command-line-only control")
        else:
            args.image.write_bytes(image)
    except (OSError, ValueError) as error:
        parser.exit(1, f"addison zram control: {error}\n")
    print(f"Image {len(image)} bytes, SHA-256 {hashlib.sha256(image).hexdigest()}")


if __name__ == "__main__":
    main()
