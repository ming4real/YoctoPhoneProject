#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Repackage the verified Addison recovery kernel without its userspace."""

import argparse
import gzip
import hashlib
import lzma
import struct
import subprocess
import tempfile
from pathlib import Path


DONOR_SHA256 = "cb5553a397cdc405e2d43383d4faf25a5c271c1252271f695bad5660564afc61"
PAGE_SIZE = 2048
BOARD_IDS = ((0x41, 0x8100), (0x41, 0x82A0), (0x42, 0x8300),
             (0x42, 0x8400), (0x43, 0x8700))
STORAGE = ("/soc/sdhci@7824900", "/soc/sdhci@7864900")
BOOT_HEADER = struct.Struct("<8s10I16s512s32s1024s")
QCDT_HEADER = struct.Struct("<4sII")
QCDT_ENTRY = struct.Struct("<6I")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def align(size):
    return (size + PAGE_SIZE - 1) & -PAGE_SIZE


def pad(data):
    return data.ljust(align(len(data)), b"\0")


def run(*args, data=None):
    return subprocess.run(args, input=data, stdout=subprocess.PIPE, check=True).stdout


def image_id(sections):
    digest = hashlib.sha1(usedforsecurity=False)
    for data in sections:
        digest.update(data)
        digest.update(struct.pack("<I", len(data)))
    return digest.digest().ljust(32, b"\0")


def unpack(image):
    header = BOOT_HEADER.unpack_from(image)
    magic, ksize, kaddr, rsize, raddr, ssize, saddr, tags, page, dsize, osver = header[:11]
    require((magic, page, ssize, osver) == (b"ANDROID!", PAGE_SIZE, 0, 0x20040134),
            "unexpected legacy boot header")
    require((kaddr, raddr, saddr, tags) == (0x80008000, 0x81000000, 0x80F00000, 0x80000100),
            "unexpected boot header addresses")
    sections = []
    start = page
    for size in (ksize, rsize, ssize, dsize):
        require(start + align(size) <= len(image), "truncated boot payload")
        require(not any(image[start + size:start + align(size)]), "incorrect payload padding")
        sections.append(image[start:start + size])
        start += align(size)
    require(start == len(image) and image_id(sections) == header[-2],
            "legacy payload ID or image size mismatch")
    return header, sections


def canonical_dts(path):
    return run("dtc", "-qqq", "-s", "-I", "dtb", "-O", "dts", path)


def disable_storage(donor_dt):
    original = run("lz4", "-qdc", data=donor_dt)
    require(QCDT_HEADER.unpack_from(original) == (b"QCDT", 2, len(BOARD_IDS)),
            "unexpected donor QCDT")
    result = bytearray(original)
    next_slot = PAGE_SIZE
    with tempfile.TemporaryDirectory() as temp:
        dtb = Path(temp) / "variant.dtb"
        for index, (platform, subtype) in enumerate(BOARD_IDS):
            entry = QCDT_HEADER.size + index * QCDT_ENTRY.size
            soc, plat, sub, revision, offset, length = QCDT_ENTRY.unpack_from(original, entry)
            require((soc, plat, sub, revision) == (293, platform, subtype, 0),
                    f"unexpected QCDT board IDs at entry {index}")
            require(offset == next_slot and length % PAGE_SIZE == 0
                    and offset + length <= len(original), f"invalid QCDT slot {index}")
            magic, size = struct.unpack_from(">II", original, offset)
            require(magic == 0xD00DFEED and 40 <= size <= length, f"invalid FDT at entry {index}")
            dtb.write_bytes(original[offset:offset + size])
            before = canonical_dts(dtb)
            statuses = []
            for node in STORAGE:
                status = run("fdtget", "-t", "s", dtb, node, "status").decode().strip()
                require(status in ("okay", "ok"), f"unexpected donor status for {node}")
                statuses.append(status)
                run("fdtput", "-t", "s", dtb, node, "status", "disabled")
                require(run("fdtget", "-t", "s", dtb, node, "status").strip() == b"disabled",
                        f"could not disable {node}")
            updated = dtb.read_bytes()
            require(len(updated) <= length, f"DTB does not fit its donor slot at entry {index}")
            result[offset:offset + length] = updated.ljust(length, b"\0")
            for node, status in zip(STORAGE, statuses):
                run("fdtput", "-t", "s", dtb, node, "status", status)
            require(canonical_dts(dtb) == before, f"unintended DT change at entry {index}")
            print(f"QCDT[{index}] MSM {soc}, board {plat:#x}/{sub:#x}: both SDHCI nodes disabled")
            next_slot += length
    require(next_slot == len(original), "unexpected extra QCDT data")
    # This level and block size also reproduce the donor's original LZ4 data.
    compressed = run("lz4", "-q", "-9", "-B7", "-c", data=result)
    require(compressed[:7] == donor_dt[:7], "LZ4 frame descriptor differs from the donor")
    require(run("lz4", "-qdc", data=compressed) == result, "QCDT round trip failed")
    return compressed


def make_image(donor, ramdisk):
    require(hashlib.sha256(donor).hexdigest() == DONOR_SHA256, "donor SHA-256 mismatch")
    header, sections = unpack(donor)
    kernel, donor_ramdisk, second, donor_dt = sections
    arm64 = gzip.decompress(kernel)
    require(arm64[56:60] == b"ARMd", "donor does not contain a gzip arm64 Image")
    require(len(ramdisk) <= len(donor_ramdisk)
            and lzma.decompress(ramdisk, format=lzma.FORMAT_ALONE).startswith(b"070701"),
            "replacement ramdisk must be LZMA-alone newc and fit the donor size")
    dt = disable_storage(donor_dt)
    payloads = [kernel, ramdisk, second, dt]
    updated = list(header)
    updated[3], updated[9], updated[-2] = len(ramdisk), len(dt), image_id(payloads)
    boot_page = BOOT_HEADER.pack(*updated) + donor[BOOT_HEADER.size:PAGE_SIZE]
    image = boot_page + b"".join(pad(payload) for payload in payloads)
    require(unpack(image) == (tuple(updated), payloads), "repacked boot image did not round trip")
    print(f"Unchanged kernel SHA-256 {hashlib.sha256(kernel).hexdigest()}")
    print(f"Load fields: kernel {header[2]:#010x}, ramdisk {header[4]:#010x}, "
          f"second {header[6]:#010x}, tags {header[7]:#010x}")
    print(f"Image {len(image)} bytes, SHA-256 {hashlib.sha256(image).hexdigest()}")
    return image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="compare instead of writing the image")
    for name in ("donor", "ramdisk", "image"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        image = make_image(args.donor.read_bytes(), args.ramdisk.read_bytes())
        if args.verify:
            require(args.image.read_bytes() == image, "deployed image differs from the expected build")
        else:
            args.image.write_bytes(image)
    except (ValueError, OSError, lzma.LZMAError, struct.error, subprocess.CalledProcessError) as error:
        parser.exit(1, f"addison diagnostic boot image: {error}\n")


if __name__ == "__main__":
    main()
