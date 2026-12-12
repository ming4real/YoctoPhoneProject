#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Pack and check the legacy format used by the Addison recovery boot image."""

import argparse
import gzip
import hashlib
import struct
import subprocess
import tempfile
from pathlib import Path


PAGE_SIZE = 2048
KERNEL_ADDR = 0x80008000
RAMDISK_ADDR = 0x81000000
SECOND_ADDR = 0x80F00000
TAGS_ADDR = 0x80000100
OS_VERSION = 0x20040134  # Reference recovery's legacy os_version field.
SOC_ID = 293
SOC_REVISION = 0
BOARD_IDS = ((0x41, 0x8100), (0x41, 0x82A0), (0x42, 0x8300),
             (0x42, 0x8400), (0x43, 0x8700))
COMPATIBLES = ["motorola,addison", "qcom,msm8953"]
CMDLINE = b"rdinit=/init loglevel=7"
BOOT_HEADER = struct.Struct("<8s10I16s512s32s1024s")
QCDT_HEADER = struct.Struct("<4sII")
QCDT_ENTRY = struct.Struct("<6I")
FDT_HEADER = struct.Struct(">10I")
# The captured Motorola handoff adds over 4 KiB of data to the packed DTB.
FDT_FIXUP_SPACE = 8 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def align(size):
    return (size + PAGE_SIZE - 1) & -PAGE_SIZE


def pad(data):
    return data.ljust(align(len(data)), b"\0")


def run(*args, data=None):
    return subprocess.run(args, input=data, stdout=subprocess.PIPE, check=True).stdout


def dt_property(dtb, kind, node, key):
    values = run("fdtget", "-t", kind, dtb, node, key).decode().split()
    return [int(value, 16) for value in values] if kind == "x" else values


def pad_fdt_for_fixups(data):
    # fdtput packs each edited tree. The Motorola loader needs space inside
    # fdt_totalsize before it can apply its initial runtime fixups.
    magic, size, _, strings_offset, _, _, _, _, strings_size, _ = FDT_HEADER.unpack_from(data)
    require(magic == 0xD00DFEED and len(data) == size == strings_offset + strings_size,
            "expected a packed FDT after editing board IDs")
    blob = bytearray(data) + bytes(FDT_FIXUP_SPACE)
    struct.pack_into(">I", blob, 4, len(blob))
    return bytes(blob)


def make_qcdt(dtb):
    require(dt_property(dtb, "x", "/", "qcom,msm-id") == [SOC_ID, SOC_REVISION],
            "unexpected MSM IDs in source DTB")
    require(dt_property(dtb, "x", "/", "qcom,board-id") ==
            [cell for pair in BOARD_IDS for cell in pair], "unexpected board IDs in source DTB")
    table = bytearray(QCDT_HEADER.pack(b"QCDT", 2, len(BOARD_IDS)))
    offset = align(len(table) + QCDT_ENTRY.size * len(BOARD_IDS) + 4)
    blobs = []
    with tempfile.TemporaryDirectory() as temp:
        variant = Path(temp) / "variant.dtb"
        for platform, subtype in BOARD_IDS:
            variant.write_bytes(dtb.read_bytes())
            run("fdtput", "-t", "x", variant, "/", "qcom,board-id", f"{platform:x}", f"{subtype:x}")
            blob = pad(pad_fdt_for_fixups(variant.read_bytes()))
            table += QCDT_ENTRY.pack(SOC_ID, platform, subtype, SOC_REVISION, offset, len(blob))
            blobs.append(blob)
            offset += len(blob)
    return pad(bytes(table) + bytes(4)) + b"".join(blobs)


def payload_id(sections):
    digest = hashlib.sha1(usedforsecurity=False)
    for data in sections:
        digest.update(data)
        digest.update(struct.pack("<I", len(data)))
    return digest.digest().ljust(32, b"\0")


def validate_qcdt(data):
    require(QCDT_HEADER.unpack_from(data) == (b"QCDT", 2, len(BOARD_IDS)),
            "unexpected QCDT version or entry count")
    table_end = QCDT_HEADER.size + len(BOARD_IDS) * QCDT_ENTRY.size
    expected_offset = align(table_end + 4)
    require(not any(data[table_end:expected_offset]), "unexpected QCDT table padding")
    with tempfile.TemporaryDirectory() as temp:
        variant = Path(temp) / "variant.dtb"
        for index, (platform, subtype) in enumerate(BOARD_IDS):
            entry = QCDT_ENTRY.unpack_from(data, QCDT_HEADER.size + index * QCDT_ENTRY.size)
            soc, plat, sub, revision, offset, length = entry
            require((soc, plat, sub, revision) == (SOC_ID, platform, subtype, SOC_REVISION),
                    f"incorrect QCDT IDs at entry {index}")
            require(offset == expected_offset and length and length % PAGE_SIZE == 0
                    and offset + length <= len(data), f"invalid DTB range at entry {index}")
            magic, total_size, _, strings_offset, _, _, _, _, strings_size, _ = FDT_HEADER.unpack_from(data, offset)
            require(magic == 0xD00DFEED and 40 <= total_size <= min(length, 2 * 1024**2),
                    f"invalid FDT at entry {index}")
            used_size = strings_offset + strings_size
            require(total_size - used_size == FDT_FIXUP_SPACE and not any(data[offset + used_size:offset + length]),
                    f"missing or nonzero FDT fixup padding at entry {index}")
            variant.write_bytes(data[offset:offset + total_size])
            require(dt_property(variant, "s", "/", "compatible") == COMPATIBLES,
                    f"incorrect compatible strings at entry {index}")
            require(dt_property(variant, "x", "/", "qcom,msm-id") == [soc, revision],
                    f"FDT MSM IDs disagree with QCDT entry {index}")
            require(dt_property(variant, "x", "/", "qcom,board-id") == [plat, sub],
                    f"FDT board ID disagrees with QCDT entry {index}")
            print(f"QCDT[{index}] MSM {soc}, board {plat:#x}/{sub:#x}, DTB {total_size} bytes")
            expected_offset += length
    require(expected_offset == len(data), "unexpected extra data in the QCDT table")


def inspect(image, expected_cmdline=CMDLINE):
    (magic, ksize, kaddr, rsize, raddr, ssize, saddr, taddr, page, dsize, osver,
     name, cmdline, image_id, extra) = BOOT_HEADER.unpack_from(image)
    require(magic == b"ANDROID!" and page == PAGE_SIZE, "wrong boot image magic or page size")
    require((kaddr, raddr, saddr, taddr) == (KERNEL_ADDR, RAMDISK_ADDR, SECOND_ADDR, TAGS_ADDR),
            "wrong boot image addresses")
    require(ksize and rsize and dsize and ssize == 0, "missing or unexpected boot payload")
    require(osver == OS_VERSION and not any(name) and not any(extra)
            and cmdline.rstrip(b"\0") == expected_cmdline, "unexpected legacy boot header fields")

    start = page
    sections = []
    for size in (ksize, rsize, ssize, dsize):
        require(start + align(size) <= len(image), "truncated boot image payload")
        require(not any(image[start + size:start + align(size)]), "nonzero payload padding")
        sections.append(image[start:start + size])
        start += align(size)
    require(start == len(image), "unexpected trailing data in boot image")
    require(payload_id(sections) == image_id, "legacy payload ID mismatch")

    kernel = gzip.decompress(sections[0])
    require(kernel[56:60] == b"ARM\x64", "kernel is not an AArch64 Image")
    text_offset, memory_size = struct.unpack_from("<QQ", kernel, 8)
    require(memory_size >= len(kernel), "invalid kernel memory footprint")
    # Check the literal header address and a placement aligned per the arm64 boot ABI.
    aligned_start = (kaddr & -(2 * 1024**2)) + text_offset
    kernel_end = max(kaddr, aligned_start) + memory_size
    require(kernel_end <= raddr, "decompressed kernel footprint overlaps the ramdisk load address")
    require(gzip.decompress(sections[1]).startswith(b"070701"), "ramdisk is not a gzip newc archive")
    require(sections[3].startswith(b"\x04\x22\x4d\x18"), "expected LZ4-framed QCDT")

    print(f"Android legacy header, {page}-byte pages, {len(image)} bytes")
    print(f"Kernel {ksize} bytes at {kaddr:#010x}, memory footprint {memory_size} bytes, "
          f"conservative end {kernel_end:#010x}")
    print(f"Ramdisk {rsize} bytes at {raddr:#010x}; tags {taddr:#010x}; QCDT LZ4 {dsize} bytes")
    validate_qcdt(run("lz4", "-qdc", data=sections[3]))
    print(f"SHA256 {hashlib.sha256(image).hexdigest()}")


def pack(kernel, ramdisk, dtb, output, cmdline=CMDLINE):
    dt = run("lz4", "-q", "-B7", "-c", data=make_qcdt(dtb))
    sections = [kernel.read_bytes(), ramdisk.read_bytes(), b"", dt]
    header = BOOT_HEADER.pack(
        b"ANDROID!", len(sections[0]), KERNEL_ADDR, len(sections[1]), RAMDISK_ADDR,
        0, SECOND_ADDR, TAGS_ADDR, PAGE_SIZE, len(dt), OS_VERSION, b"", cmdline,
        payload_id(sections), b"",
    )
    image = pad(header) + b"".join(pad(section) for section in sections)
    inspect(image, cmdline)
    output.write_bytes(image)
    output.with_name("addison-dt.img").write_bytes(dt)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keep-unused-clocks", action="store_true", help="add clk_ignore_unused for diagnostics")
    parser.add_argument("--root-partlabel", help="boot from this ext4 GPT partition instead of the RAM shell")
    commands = parser.add_subparsers(dest="command", required=True)
    pack_parser = commands.add_parser("pack")
    for name in ("kernel", "ramdisk", "dtb", "output"):
        pack_parser.add_argument(name, type=Path)
    commands.add_parser("inspect").add_argument("image", type=Path)
    args = parser.parse_args()
    try:
        cmdline = CMDLINE
        if args.root_partlabel:
            label = args.root_partlabel
            require(label.isascii() and all(char.isalnum() or char in "_-" for char in label),
                    "invalid root partition label")
            cmdline = f"root=PARTLABEL={label} rootwait rw rootfstype=ext4 loglevel=7".encode()
        if args.keep_unused_clocks:
            cmdline += b" clk_ignore_unused"
        if args.command == "pack":
            pack(args.kernel, args.ramdisk, args.dtb, args.output, cmdline)
        else:
            inspect(args.image.read_bytes(), cmdline)
    except (ValueError, OSError, struct.error, subprocess.CalledProcessError) as error:
        parser.exit(1, f"addison-bootimg: {error}\n")


if __name__ == "__main__":
    main()
