# Moto Z Play (Addison) temporary Linux boot

This document records the bring-up in chronological order. Commands in the historical trials refer to the configurations and intermediate artifacts available at the time. The [v0.1-bringup guide](../README.md) contains the supported build and boot instructions. Its mainline target includes ramoops by default. The separate ramoops and timed-capture configurations and the mainline packaging overrides were retired after validation. Paths under `build/` refer to evidence retained in the original workspace.

Wrynose RAM-boot prototype, 8 December 2026. See the [layer boundary decision](adr-001-ram-boot-layer-boundary.md).

The target is the Motorola Moto Z Play XT1635-02 (`addison`), an arm64 phone based on Qualcomm MSM8953 (Snapdragon 625). The bootloader is already unlocked and communicates over Fastboot. The first milestone is an interactive shell in a Yocto initramfs running entirely from RAM, with the installed Android system and existing partitions untouched. The recommended starting point is Wrynose's Linux 6.18 with an Addison-specific device tree, packed in the legacy Android boot image format and loaded by Motorola's stock bootloader. [Addison device and variant reference](https://wiki.oddsolutions.us/devices/addison/)

## What can be reused

| Source | Findings and relevance |
| --- | --- |
| Mainline Linux | Linux 6.18 already has the MSM8953 SoC description, including clocks, power domains, pinctrl, interconnects, and DWC3 with a USB 2.0 PHY. It ships a DTB for the Moto G5 Plus (`potter`), which configures USB in peripheral mode. Current upstream also lists the Moto One (`deen`), which illustrates USB-C role handling on a related board. Neither the 6.18 nor current upstream DTB list includes Addison. Use these boards as source references and verify the actual wiring against Addison. [Linux 6.18 SoC DTSI](https://github.com/torvalds/linux/blob/v6.18/arch/arm64/boot/dts/qcom/msm8953.dtsi) · [Potter DTS](https://github.com/torvalds/linux/blob/v6.18/arch/arm64/boot/dts/qcom/msm8953-motorola-potter.dts) · [Deen DTS](https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/qcom/msm8953-motorola-deen.dts) · [Current DTB list](https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/qcom/Makefile) |
| postmarketOS (now Nura) | The Addison port is archived. Its aarch64 device package depends on `linux-motorola-addison`, a downstream 3.18.120 kernel from KB-E's Addison fork. The recipe builds a Qualcomm QCDT table with `dtbTool`, and the device metadata records the boot image layout. [Device package](https://gitlab.nura.eco/nura/pmaports/-/blob/main/device/archived/device-motorola-addison/APKBUILD) · [Kernel package](https://gitlab.nura.eco/nura/pmaports/-/blob/main/device/archived/linux-motorola-addison/APKBUILD) · [Device metadata](https://gitlab.nura.eco/nura/pmaports/-/blob/main/device/archived/device-motorola-addison/deviceinfo) |
| Shared MSM8953 port | Nura's generic MSM8953 package uses the modern `msm8953-mainline/linux` fork. The fork's default branch and the 7.1.3 branch checked for this review contain no Addison DTS. The shared kernel is a source of MSM8953 patches if 6.18 has a specific gap. [Generic device package](https://gitlab.nura.eco/nura/pmaports/-/tree/main/device/community/device-qcom-msm8953) · [Shared kernel recipe](https://gitlab.nura.eco/nura/pmaports/-/blob/main/device/community/linux-postmarketos-qcom-msm8953/APKBUILD) · [MSM8953 kernel fork](https://github.com/msm8953-mainline/linux) |
| Other Addison ports | The community Ubuntu Touch tree uses Halium 9 and its documented installation depends on Android-derived components and partition images. There is also a historical Sailfish OS community port report. No independently verified modern-kernel Addison boot was found. LineageOS supplies downstream kernel and board sources, including several Addison board-revision DTS files. They are useful for tracing hardware and bootloader IDs. [Ubuntu Touch port](https://github.com/addison-experimentations/ubports-motorola-addison) · [Sailfish OS thread](https://talk.maemo.org/showthread.php?t=99669) · [LineageOS kernel](https://github.com/LineageOS/android_kernel_motorola_msm8953/tree/lineage-18.1/arch/arm/boot/dts/qcom) |
| Yocto BSPs | Qualcomm's `meta-qcom` has a Wrynose branch, but its machine list has no Addison or MSM8953 machine. No ready-to-use Addison Yocto BSP was found. The project's kas configuration already includes the local Wrynose-compatible `meta-yoctophone-bsp` layer and the needed OpenEmbedded layers. [meta-qcom Wrynose machines](https://api.github.com/repos/qualcomm-linux/meta-qcom/contents/conf/machine?ref=wrynose) · [Project kas entry point](../kas/yoctophone.yaml) |

### Existing Yocto recipes

- The pinned OpenEmbedded-Core has `linux-yocto_6.18.bb` (6.18.59 at the checked revision). An Addison-scoped append can reuse its kernel tooling while extending its machine compatibility and supplying the board config and DT. The core initramfs image recipes are examples for packaging, with live-root and installer hooks that the RAM-only image does not need. The same OE-Core pin sets the glibc minimum kernel to 5.15. A 3.18 diagnostic, if needed, would require a separately compatible userspace. [Pinned kernel recipe](https://git.openembedded.org/openembedded-core/tree/meta/recipes-kernel/linux/linux-yocto_6.18.bb?id=1dc4b90903b014a610c753ce0cc65b343a17796b) · [Pinned initramfs example](https://git.openembedded.org/openembedded-core/tree/meta/recipes-core/images/core-image-minimal-initramfs.bb?id=1dc4b90903b014a610c753ce0cc65b343a17796b)
- The pinned `meta-oe` provides `android-tools-native` with a legacy `--dt` section. The BSP uses a host-side packer and validator with OE's `dtc-native` and `lz4-native` to reproduce the header, OS-version field, and compressed QCDT format verified against the donor. Use Android SDK Platform-Tools for the Fastboot transfer. [meta-oe recipe](https://github.com/openembedded/meta-openembedded/blob/e720cf76b3437f106682805e21e9dfcd0558d6ea/meta-oe/recipes-devtools/android-tools/android-tools_5.1.1.r37.bb) · [Legacy DT packaging patch](https://github.com/openembedded/meta-openembedded/blob/e720cf76b3437f106682805e21e9dfcd0558d6ea/meta-oe/recipes-devtools/android-tools/android-tools/core/0009-mkbootimg-Add-dt-parameter-to-specify-DT-image.patch)

## Stock bootloader and image layout

The official `twrp-3.7.0_9-0-addison.img` donor matched Team Win's SHA-256 `cb5553a397cdc405e2d43383d4faf25a5c271c1252271f695bad5660564afc61`. Offline inspection confirmed a legacy `ANDROID!` header with a separate LZ4-framed QCDT v2 payload and no second stage. The header uses a `dt_size` field that newer AOSP tooling may interpret as a header version. The build reproduces that layout and its SHA-1 payload ID, and retains the donor's legacy OS-version field `0x20040134`. [Addison device metadata](https://gitlab.nura.eco/nura/pmaports/-/blob/main/device/archived/device-motorola-addison/deviceinfo) · [LineageOS BoardConfig](https://github.com/LineageOS/android_device_motorola_addison/blob/lineage-18.1/BoardConfig.mk#L87) · [AOSP header versions](https://source.android.com/docs/core/architecture/bootloader/boot-image-header) · [Team Win donor checksum](https://dl.twrp.me/addison/twrp-3.7.0_9-0-addison.img.sha256)

| Field | Reference value to verify against the donor |
| --- | --- |
| Image alignment | 2,048 bytes |
| Base and kernel offset | `0x80000000` and `0x00008000` → `0x80008000` |
| Ramdisk offset | `0x01000000` → `0x81000000` |
| Second-stage offset | `0x00f00000` → `0x80f00000`. The postmarketOS metadata selects a separate QCDT section. |
| Tags offset | `0x00000100` → `0x80000100` |
| Kernel and ramdisk | Both the donor and prototype use arm64 `Image.gz`. The donor contains an LZMA ramdisk. The prototype uses an external gzip-compressed newc cpio archive and enables `CONFIG_RD_GZIP`. |

The donor has five QCDT entries for MSM8953 platform 293, SoC revision zero, and board IDs `41/8100`, `41/82a0`, `42/8300`, `42/8400`, and `43/8700` (hexadecimal). QCDT v2 carries no PMIC tuple. The packer produces a matching DTB for each entry with the same minimal mainline hardware description and the entry's own board ID. It checks the decompressed kernel's memory footprint against the ramdisk address and checks DTB sizes and packaging alignment. For both images, placing the entire DTB literally at the tags address would cross the nominal kernel start. Qualcomm LK can override these header addresses. The stock loader's actual addresses and x0 handoff remain to be verified on this phone. The LineageOS 16 MiB boot partition size is separate from the Fastboot RAM download limit. [Vendor revision example](https://github.com/LineageOS/android_kernel_motorola_msm8953/blob/lineage-18.1/arch/arm/boot/dts/qcom/msm8953-addison-p7.dts) · [Qualcomm LK address override](https://android.googlesource.com/kernel/lk/+/9d6e28f24ba01e563d0b3801c6c6c95d756db623/app/aboot/aboot.c) · [AArch64 boot protocol](https://docs.kernel.org/arch/arm64/booting.html)

After review, use bootloader Fastboot and read `product`, `version-bootloader`, and `max-download-size` where reported. An Addison owner reported that `fastboot boot twrp-3.7.0_9-0-addison.img` reached recovery. This is evidence for temporary boot on at least one Addison setup. The policy and limits of this XT1635-02's bootloader remain unverified. If a hardware control is needed, use the matching recovery only to check boot handoff and USB enumeration, with partition mounts and writes avoided. Then use `fastboot boot <addison-boot.img>` for the RAM-only payload. A successful download or `OKAY` does not establish that the kernel or initramfs ran. [Addison recovery boot report](https://community.e.foundation/t/installation-on-moto-z-play-stuck-at-about-80-or-so-cant-exit-out/56183) · [AOSP Fastboot protocol](https://android.googlesource.com/platform/system/core/+/refs/heads/main/fastboot/README.md)

Treat lk2nd as a fallback if the stock bootloader cannot hand off to the modern kernel. The upstream `lk2nd-msm8953` device list includes Potter and Deen, with no Addison entry. An Addison port would need its own matching data and validation. Evaluate it only if both stages can be started from RAM, first stock Fastboot into lk2nd and then lk2nd Fastboot into the Linux image. If a known-good reference image is rejected by the stock loader, stop to diagnose the exact reply and firmware version. Flashing recovery, boot, or lk2nd falls outside this plan. [lk2nd device list](https://github.com/msm8916-mainline/lk2nd/blob/main/Documentation/devices.md) · [lk2nd boot and Fastboot behavior](https://github.com/msm8916-mainline/lk2nd)

## USB shell and first milestone

Fastboot's USB interface belongs to the bootloader. Linux must independently probe its USB device controller (UDC), PHY, clocks and supplies, and select the peripheral role. The first image fixes DWC3 to high-speed peripheral mode, wires the QUSB2 PHY to the donor's PM8953 L3, L7 and L13 supplies, and holds the FSUSB42 USB switch select low on PMIC GPIO 6 as described downstream. Start with a direct USB-A to USB-C data cable. FUSB302 Type-C negotiation, USB-C to USB-C behavior, and Motorola's SuperSpeed switch are still unverified and outside the first image. No separately loaded firmware was added for this path. [Motorola common DTS](https://github.com/LineageOS/android_kernel_motorola_msm8953/blob/lineage-18.1/arch/arm/boot/dts/qcom/msm8953-moto-common.dtsi)

Use a single CDC ACM serial gadget through configfs. A small PID 1 in the external cpio initramfs mounts `proc`, `sysfs`, `devtmpfs`, and configfs, binds the ACM function to the UDC, and starts a BusyBox shell or getty on `/dev/ttyGS0`. The Linux host should see a fresh USB device and a `/dev/ttyACM*` node. Include the kernel storage-free boot path, initramfs decompressor, Qualcomm DWC3 and PHY dependencies, gadget and configfs support, and ACM in the kernel config. Keep drivers needed for the shell built in where practical. The console is for a directly attached lab host. [Kernel configfs guide](https://docs.kernel.org/usb/gadget_configfs.html) · [Kernel gadget serial guide](https://docs.kernel.org/usb/gadget_serial.html)

ECM with a small SSH server is a later option once gadget enumeration works. ADB requires FunctionFS and an `adbd` implementation, so it adds dependencies while relying on the same USB device-mode path. ACM becomes available after Linux starts and provides no early kernel output. If Fastboot disconnects and no ACM device appears, collect the host's USB events and distinguish bootloader rejection, kernel handoff, PID 1, and UDC or gadget setup failures. For earlier logs, investigate a confirmed board UART or a verified reserved-memory ramoops setup. The downstream `ttyHSL0` command line alone does not establish an accessible UART or the corresponding mainline console.

## Build and inspect the artifacts

From the repository root with kas and the Yocto host dependencies installed, run the build:

```sh
KAS_BUILD_DIR="$PWD/build/addison" kas build kas/addison.yaml
```

Artifacts are in `build/addison/tmp/deploy/images/addison/`. The deliverable is `addison-boot.img`. The same directory contains the deployed `Image.gz`, the board DTB `msm8953-motorola-addison.dtb`, the LZ4-framed `addison-dt.img`, and `yoctophone-initramfs-addison.cpio.gz`. The build uses the existing kas downloads and sstate settings. The kernel recipe is `linux-yocto_6.18.bb` with an Addison-scoped append pinned to Linux stable `v6.18.59`, commit `1253a6aa5d104312bf0992afacc15220ae35bdf9`, which is also the OE-Core recipe's upstream baseline.

The recipe checks the image as part of packaging. With host Python 3, `fdtget`, `lz4`, and `cpio`, recheck the deployed image and list the archive contents separately.

```sh
deploy=build/addison/tmp/deploy/images/addison
python3 layers/project/meta-yoctophone-bsp/recipes-bsp/addison-boot-image/files/addison-bootimg.py \
    inspect "$deploy/addison-boot.img"
fdtget "$deploy/msm8953-motorola-addison.dtb" / compatible
gzip -dc "$deploy/yoctophone-initramfs-addison.cpio.gz" | cpio -itv
```

### Validation results

The documented kas command completed all 1,915 BitBake tasks on Debian 13 with kas 5.5. The kernel identified itself as `6.18.59-yocto-standard`. Offline inspection compared the generated image with the checksummed donor and with the three independently deployed payload files.

| Check | Result |
| --- | --- |
| Boot image | 4,235,264 bytes. The 2,048-byte alignment, load addresses, legacy OS-version field, and SHA-1 payload ID verified. |
| Kernel and ramdisk | The arm64 Image header reported a 6,815,744-byte kernel memory footprint. Using the header address gives a conservative end at `0x80688000`, below the ramdisk load address at `0x81000000`. |
| Device tree | The DTB compiled with `motorola,addison` and `qcom,msm8953` compatibility and high-speed peripheral USB. All five QCDT entries match the donor's tuples, and each carries its own correctly tagged DTB. |
| Initramfs | The 1,916,951-byte gzip/newc archive contained the executable `/init` byte for byte, the arm64 BusyBox shell, and the required mount points. The manifest contains BusyBox, libc, the alternatives helper, and the RAM init package. |

Boot image SHA-256 `719132cb3aebcab68ffc596f3fcb8bcb956ba67a4fd99561e978cf12473c92a0`.

The repeat build used a fresh build directory and the same pinned sources. It reused the shared dependency cache and reran the kernel compile, initramfs root filesystem, and boot image packaging tasks. The boot image, kernel, board DTB, compressed QCDT, and compressed initramfs all matched byte for byte.

```sh
KAS_BUILD_DIR="$PWD/build/addison-repro" kas shell kas/addison.yaml -c \
    'bitbake -C rootfs yoctophone-initramfs && bitbake -C compile virtual/kernel addison-boot-image'

original=build/addison/tmp/deploy/images/addison
repeat=build/addison-repro/tmp/deploy/images/addison
for artifact in addison-boot.img Image.gz msm8953-motorola-addison.dtb \
    addison-dt.img yoctophone-initramfs-addison.cpio.gz; do
    cmp "$original/$artifact" "$repeat/$artifact" || exit 1
done
```

The local build evidence is in `build/addison/final-build.log`, `build/addison/validation.log`, and `build/addison/reproducibility.log`. BitBake reported non-fatal warnings for the empty software layer and the shared sstate cache's per-build hash-equivalence database. The forced rebuild also reported the expected task-taint warnings.

## First Yocto hardware test

The first attempt on the unlocked XT1635-02 used the following command from the repository root.

```sh
fastboot boot build/addison/tmp/deploy/images/addison/addison-boot.img
```

Fastboot transferred 4,136 KiB and reported `Booting OKAY`. USB disconnected. About 52 seconds later, the original Motorola Android USB device enumerated and the phone booted Android. No CDC ACM interface was observed. Android denied access to pstore and `/proc/last_kmsg` was unavailable. The 4,136 KiB transfer matches the size of the Yocto artifact inspected above.

The Fastboot response confirms that the bootloader acknowledged the command. No retrieved evidence shows whether it entered the Yocto kernel, which DTB it passed, or whether `/init` or USB gadget setup ran. The 52-second interval does not establish a watchdog reset. The current prototype has no ramoops capture configured, so the Android-side pstore result cannot resolve the failure stage. [AOSP Fastboot protocol](https://android.googlesource.com/platform/system/core/+/refs/heads/main/fastboot/README.md)

## Team Win recovery as a hardware control

The reference is the official `twrp-3.7.0_9-0-addison.img`, obtained from Team Win and stored locally under its release filename in `build/addison-reference/`. Team Win identifies the 2016 Moto Z Play as `addison`, and the Addison model list includes XT1635-02. An Addison owner reported reaching TWRP with `fastboot boot` using this exact filename. That report does not identify the XT1635 sales variant or establish that this handset's bootloader will behave the same way. [Team Win device page](https://twrp.me/motorola/motorolamotozplay2016.html) · [Official download page](https://dl.twrp.me/addison/twrp-3.7.0_9-0-addison.img.html) · [Supported model list](https://wiki.oddsolutions.us/devices/addison/) · [Reported temporary boot](https://community.e.foundation/t/installation-on-moto-z-play-stuck-at-about-80-or-so-cant-exit-out/56183)

The file matched Team Win's published SHA-256 `cb5553a397cdc405e2d43383d4faf25a5c271c1252271f695bad5660564afc61`. GnuPG verified the detached RSA signature against the public key linked from Team Win's download index, fingerprint `9570 7D42 307C 9D41 D09B F709 1D85 97D7 891A 43DF`. The key was taken from the official HTTPS site and used in a temporary keyring. [Team Win download index and public key link](https://dl.twrp.me/addison/) · [Checksum and signature links](https://dl.twrp.me/addison/twrp-3.7.0_9-0-addison.img.html)

### Binary comparison

Both use legacy `ANDROID!` headers, 2,048-byte pages, empty board names and extra command lines, and the same OS-version field `0x20040134`. The header addresses match exactly. Kernel `0x80008000`, ramdisk `0x81000000`, second stage `0x80f00000`, and tags `0x80000100`. Both have a zero-length second stage, matching recomputed SHA-1 payload IDs, and no bytes beyond the padded DT section. These are header values. The effective addresses used by the stock bootloader are still unknown.

| Field | Official TWRP | Generated Yocto |
| --- | --- | --- |
| Total size | 16,451,584 bytes | 4,235,264 bytes |
| Kernel envelope | Single gzip member containing an arm64 `Image` (`ARMd`), with no appended bytes | Same format |
| Kernel release | `3.18.140-perf-gc33cd746d0a1-dirty` | `6.18.59-yocto-standard` |
| Kernel size on disk / uncompressed | 7,545,023 / 17,443,328 bytes | 2,297,614 / 6,373,384 bytes |
| arm64 Image header | `text_offset=0x80000`, `image_size=0x12a0000`, `flags=0x0` | `text_offset=0x0`, `image_size=0x680000`, `flags=0xa` |
| Boot header command line | `androidboot.hardware=qcom ehci-hcd.park=3 androidboot.bootdevice=7824900.sdhci androidboot.selinux=permissive buildvariant=eng` | `rdinit=/init loglevel=7` |
| Ramdisk | LZMA-alone newc cpio, 8,582,518 bytes compressed | Gzip newc cpio, 1,916,951 bytes compressed |
| Qualcomm DT section | LZ4-framed QCDT v2, 318,050 bytes. Frame advertises a 4 MiB maximum block size (`BD=0x70`). | LZ4-framed QCDT v2, 14,764 bytes. Frame advertises a 256 KiB maximum block size (`BD=0x50`). |
| DTBs | Five downstream board-revision blobs, about 249 KB each. Root compatible strings are `qcom,msm8953-addison`, `qcom,msm8953-moto`, and `qcom,msm8953`. | Five copies of the minimal mainline description with individual board IDs, 40,929 bytes each. Root compatible strings are `motorola,addison` and `qcom,msm8953`. |

Both DT sections decode on the host and contain the same five QCDT tuples for SoC ID 293 and revision zero. Every DTB's board ID matches its table entry. The arm64 Image header and actual DT contents differ despite that matching outer metadata. Both LZ4 block-size values are defined by the frame format. The comparison does not establish which values or early boot paths the Motorola loader accepts. Raw output is in `build/addison-reference/first-boot-comparison.log`. [AArch64 boot protocol](https://docs.kernel.org/arch/arm64/booting.html) · [LZ4 frame format](https://github.com/lz4/lz4/blob/dev/doc/lz4_Frame_format.md)

### Temporary recovery test

From the repository root, with the phone in bootloader Fastboot, use the verified local reference.

```sh
fastboot boot build/addison-reference/twrp-3.7.0_9-0-addison.img
```

For the original control, the relevant observations were whether the recovery UI appeared and what USB device enumerated. A successful recovery boot establishes that this handset can run the reference payload by temporary boot. The binary comparison above was performed offline. See the [partition-write gate](#persistent-ram-control-in-twrp) before any repeat boot with a no-write requirement.

## Follow-up after TWRP booted successfully

The reported TWRP success establishes that this XT1635-02 can run a temporarily loaded recovery. `dtc` decompiles [the captured working DTB](../addison-working.dtb) to exactly [the supplied DTS](../addison-working.dts). The snapshot matches the unpacked TWRP QCDT P7 tree (`0x43/0x8700`) except for the populated `/memory/reg` and additions under `/chosen`. The additions provide a concrete reference for the working handoff. Device identifiers have been omitted below.

### RAM, bootloader fixups and kernel entry

| Item | Working TWRP capture | Existing Yocto artifact |
| --- | --- | --- |
| Physical banks | `/memory/reg` gives `0x40000000 + 0x40000000` and `0x80000000 + 0x80000000` (3 GiB total). The packaged TWRP DTB had a zero-sized placeholder. | Packaged `/memory@10000000/reg` is `<0 0x10000000 0 0>`. It also requires a loader fixup. No runtime Yocto DT has been recovered. |
| Initrd | `/chosen/linux,initrd-start` and `linux,initrd-end` are one 32-bit cell each, `0x43600000` to `0x43e2f576` exclusive. The difference is exactly TWRP's compressed ramdisk size. | Packaged `/chosen` is empty. The loader must supply bounds for the Yocto payload. TWRP's actual start differs from the shared image header address `0x81000000`. |
| Command line | The effective line adds downstream scheduler options and bootloader data including `androidboot.device=addison`, `androidboot.hwrev=0x8700`, `androidboot.bootloader=0xC182`, and `androidboot.hardware.sku=XT1635-02`. There is no `console=`, `earlycon=` or `stdout-path` in the capture. | The image header supplies `rdinit=/init loglevel=7` and the kernel has an empty built-in command line. The final bootloader-generated line is unknown. The captured Android options are hardware evidence; the prototype only needs normal Linux boot arguments and live initrd bounds. |

The working `/chosen` also contains Motorola hardware and boot metadata, including `mmi,bl_sigs` and `mmi,storage` child nodes. Public Qualcomm LK code looks up `/memory`. The host `libfdt` and the 6.18 tree's bundled `libfdt` match a unit-addressed node when lookup omits the unit address. Host `fdtget` resolves `/memory` in the deployed Yocto DTB. The name difference alone is weak evidence for a failed stock-loader fixup. If diagnostics implicate the memory map, test a donor-shaped `/memory` placeholder or a separately scoped fixed-bank experiment. Retain the two address/size cells and keep the live initrd bounds under loader control. [Public LK fixup code](https://android.googlesource.com/kernel/lk/+/9d6e28f24ba01e563d0b3801c6c6c95d756db623/platform/msm_shared/dev_tree.c#200) · [Linux 6.18 libfdt](https://github.com/torvalds/linux/blob/v6.18/scripts/dtc/libfdt/fdt_ro.c)

The important static carveouts agree. The donor's `0x84300000 + 0x02500000` reservation is covered by the Yocto firmware range plus the adjacent SMEM and reserved ranges. Both describe SMEM at `0x86300000` (1 MiB), fixed modem/ADSP/WCNSS regions at `0x86c00000`, `0x8d600000`, and `0x8e700000`, panel data and splash at `0x90000000` and `0x90001000`, firmware logs covering `0xaefd2000 + 0x2e000`, and persistent RAM at `0xef000000 + 0xc0000`. The downstream tree also has dynamic reusable secure, QSEECom, ADSP, Venus and GPU pools. The mainline include has its own fixed ZAP, Venus, MBA and RMTFS reservations. Preserve the evidence-backed fixed ranges and mainline SMEM bindings. The deferred peripherals provide no reason to copy their downstream dynamic pools into this diagnostic image.

As the binary comparison shows, both images carry one gzip arm64 kernel and five QCDT v2 entries with the same matching tuples. The wrapper and load fields are shared, while the actual arm64 Image header, DTBs, LZ4 block descriptor and ramdisk compression differ. The working initrd fixup means that nominal kernel/ramdisk non-overlap is only an offline check. The loader must decompress the Image, honour its placement constraints, provide a valid DTB in `x0`, and enter at a supported exception level with the MMU off. The different arm64 `text_offset` values (`0x80000` and zero) are relevant if the stock loader forces a legacy kernel address. The capture proves the working initrd address but provides no actual kernel or DTB load address for either image. Both DTs use PSCI 1.0 via SMC, and the built Yocto kernel includes PSCI, the ARM architected timer, GIC, and gzip initrd support. None of the observed differences identifies the failing instruction or boot stage. [AArch64 boot protocol](https://docs.kernel.org/arch/arm64/booting.html)

### USB and the console path

The downstream tree and the built mainline tree target the same DWC3 core at `0x07000000` and high-speed PHY at `0x00079000`. Mainline uses its Qualcomm wrapper, reset, clocks and interconnect bindings. Both wire the high-speed PHY to PM8953 L3, L7 and L13. The Android tree also describes a SuperSpeed QMP PHY, FUSB302 on I²C at address `0x22` with TLMM GPIO 67 as interrupt, charger/Type-C role signalling, an OTG VBUS switch on GPIO 109, and an HD3SS460 SuperSpeed switch. The Yocto tree fixes high-speed peripheral mode and leaves those board role and SuperSpeed mechanisms out.

Two differences can prevent enumeration even after the kernel reaches userspace. The downstream FSUSB42 driver explicitly enables L13 and drives PMIC GPIO 6 low for the USB path. The current BSP reproduces the select level with a GPIO hog and relies on the PHY's shared L13 vote for power. Also, the captured Addison PHY writes tune bytes `73 72 07 13` at offsets `0x80` through `0x8c`. Linux 6.18 maps its MSM8953 compatible to the generic MSM8996 table, whose corresponding bytes are `f8 b3 83 c0`. This is a genuine tuning difference. Investigate it after checking the UDC probe, supply, switch and role state. Any eventual PHY correction should use supported mainline binding properties where applicable or a driver quirk grounded in the hardware values. [Motorola FSUSB42 driver](https://github.com/LineageOS/android_kernel_motorola_msm8953/blob/lineage-18.1/drivers/misc/fsusb42_mux.c) · [Linux 6.18 QUSB2 driver](https://github.com/torvalds/linux/blob/v6.18/drivers/phy/qualcomm/phy-qcom-qusb2.c)

The CDC ACM shell requires kernel entry, initramfs unpacking and execution of `/init`, a working UDC, and a bound gadget before the host sees a serial device. The image provides no configured UART output or display console on this board. Silence on host USB therefore cannot distinguish failure at kernel entry from a later gadget or electrical-path problem. The existing generic distro init remains suitable for testing USB once those earlier stages are observable.

### Smallest execution witness

1. If the physical UART can be verified and is already clocked and muxed by firmware, the smallest change is an additional boot argument in a diagnostic copy, `earlycon=msm_serial_dm,0x078af000`. Leave `rdinit=/init loglevel=7` in place. The working downstream DT enables this UARTDM v1.4 port on TLMM GPIO 4/5 with function `blsp_uart2`. The deployed mainline tree has the matching controller disabled, but the built kernel already includes `SERIAL_EARLYCON` and `SERIAL_MSM_CONSOLE`. The explicit early console uses MMIO before the normal UART probe and does not set up clocks or pinmux itself. Verify a physically accessible TX and signal levels first. A Linux 6.18 banner or other distinct printk proves execution. Silence without a verified UART path is inconclusive. If normal UART setup is needed, enable `uart_0` with mainline pinctrl and `stdout-path` in an Addison BSP-only change. [Linux 6.18 MSM serial driver](https://github.com/torvalds/linux/blob/v6.18/drivers/tty/serial/msm_serial.c)
2. With no verified UART, use the working TWRP as a readback path and first establish that it exposes `console-ramoops` and can recover a known marker after a warm reboot. Then make a small BSP-only diagnostic build with built-in `CONFIG_PSTORE`, `CONFIG_PSTORE_RAM` and `CONFIG_PSTORE_CONSOLE` and a mainline `ramoops` reserved-memory node. The current image only reserves the RAM and has `CONFIG_MISC_FILESYSTEMS` disabled, so it has no persistent console. Use the existing kernel banner as the witness. Ramoops cannot record a boot that stops before its driver registers, and a reboot may clear the backing RAM. [Linux ramoops documentation](https://docs.kernel.org/admin-guide/ramoops.html) · [Mainline ramoops DT binding](https://github.com/torvalds/linux/blob/v6.18/Documentation/devicetree/bindings/reserved-memory/ramoops.yaml)

The downstream tree describes a `0xc0000` region at `0xef000000` with `0x40000` console and pmsg sizes, `0x3f800` record size and `0x800` annotation space. The published Motorola driver rounds the record down to `0x20000` and fits one record before the console, placing the console at `0xef020000` with length `0x40000`. The 6.18 driver divides dump space differently and has no Android annotation zone. For a console-only reader-compatible experiment, verify that window on the actual recovery, bind it as a mainline `ramoops` subrange with `console-size = <0x40000>`, and reserve the rest as disjoint ranges. This avoids changing the downstream dump and message areas. Driver arithmetic predicts the window, while a known-marker readback establishes the actual compatibility and persistence. [Motorola ramoops layout](https://github.com/LineageOS/android_kernel_motorola_msm8953/blob/lineage-18.1/fs/pstore/ram.c) · [Linux 6.18 ramoops layout](https://github.com/torvalds/linux/blob/v6.18/fs/pstore/ram.c)

Keep the first diagnostic to one output path. Retain the existing boot format and USB configuration, and keep hardware changes in `meta-yoctophone-bsp`. The distro continues to own the generic init and ACM shell. This follow-up inspected existing files only.

## Persistent RAM control in TWRP

The working DT reserves `0xef000000–0xef0bffff` for ramoops. The downstream driver rounds the configured `0x3f800` record size down to `0x20000`. It fits one record before the console and places the `0x40000` console at `0xef020000–0xef05ffff`. This is the predicted live window. The verified TWRP image's embedded config enables `CONFIG_PSTORE`, `CONFIG_PSTORE_RAM`, `CONFIG_PSTORE_CONSOLE`, `CONFIG_PSTORE_PMSG`, and the Android annotation extension. Its ramdisk mounts pstore at `/sys/fs/pstore`. The console logs normal kernel output, so this control needs neither a panic nor the separate pmsg buffer. [Motorola ramoops driver](https://github.com/LineageOS/android_kernel_motorola_msm8953/blob/lineage-18.1/fs/pstore/ram.c) · [Linux ramoops documentation](https://docs.kernel.org/admin-guide/ramoops.html)

**Partition-write gate.** The verified TWRP image has an eMMC `/misc` entry in `etc/twrp.fstab`. Inspection of its actual recovery binary and `libbootloader_message_twrp.so` shows that startup calls `get_args`, which attempts to write a 2 KiB bootloader message when the misc device is available, even with no extra recovery arguments. That runs before the read-only UI prompt. The image also has `CONFIG_KALLSYMS` disabled, so an `initcall_blacklist` command-line override cannot be relied on to suppress eMMC probing. The current TWRP session can be used to verify marker injection. The reset and second boot are gated until a recovery reader with eMMC writes prevented is available. The unchanged TWRP image is unsuitable for that leg under the no-partition-write requirement. [TWRP startup source](https://github.com/TeamWin/android_bootable_recovery/blob/android-9.0/twrp.cpp)

### 1. Verify and mark the current recovery

Run these commands from the repository root in one host shell with only Addison selected in ADB. Confirm that `id` reports root, the TWRP version is the expected recovery, `/sys/fs/pstore` is mounted, and no phone storage is mounted read-write. Check the ramoops registration line in the live kernel log. An empty pstore directory is possible on the first boot.

```sh
adb devices -l
adb shell 'id; getprop ro.twrp.version; uname -r; cat /proc/mounts'
adb shell 'ls -l /sys/fs/pstore; dmesg | grep -iE "ramoops|pstore"'
adb shell cat /proc/sys/kernel/printk
```

The first number in `/proc/sys/kernel/printk` should exceed 3 so the priority-3 marker reaches console consumers. Stop before reboot if pstore registration is absent, any phone storage is mounted read-write, or the marker is missing from live `dmesg`. If pstore is supported and the mount point exists but init left it unmounted, `adb shell mount -t pstore pstore /sys/fs/pstore` mounts the RAM-backed interface without mounting a partition.

```sh
trial=$(mktemp -d "$PWD/build/addison-reference/ramoops-test.XXXXXXXX")
marker="ADDISON_RAMOOPS_$(date -u +%Y%m%dT%H%M%SZ)_${trial##*.}"
printf '%s\n' "$marker" > "$trial/marker.txt"
adb exec-out cat /proc/sys/kernel/random/boot_id > "$trial/before.boot-id"
adb shell "printf '<3>%s\n' '$marker' > /dev/kmsg"
adb exec-out dmesg > "$trial/before.dmesg"
grep -F -- "$marker" "$trial/before.dmesg"
```

### 2. Warm reset into bootloader and boot the reader

Proceed only once the repeat recovery boot has a verified way to prevent partition writes. For the warm-reset leg, hold **Volume Down** before issuing the command and keep it held until the bootloader screen appears. The verified kernel enables `CONFIG_MAGIC_SYSRQ` and `CONFIG_MSM_PRESERVE_MEM`. The SysRq reset bypasses the Android shutdown path and leaves bootloader selection to the key. ADB will disconnect at reset. An Android `bootloader` reboot can write the BCB, and the downstream Motorola reset driver explicitly forces a hard PMIC reset for that target even when memory preservation is enabled. Keep the phone powered and confirm it is in Fastboot before proceeding. [Android Pie reboot handling](https://android.googlesource.com/platform/system/core/+/pie-dev/init/reboot.cpp#500) · [Motorola reset driver](https://github.com/LineageOS/android_kernel_motorola_msm8953/blob/lineage-18.1/drivers/power/reset/msm-poweroff.c#269)

```sh
# Hold Volume Down while issuing the RAM-preserving reset.
adb shell 'printf b > /proc/sysrq-trigger'
fastboot devices
fastboot getvar product
```

The [downstream diagnostic boot target](#downstream-diagnostic-boot-target) below is the reader candidate for this leg. Complete its storage checks before using it for a repeatable two-boot control. Keep the official recovery out of the no-write reset leg because of the startup behavior above.

### 3. Recover and interpret the marker

Once ADB is back, verify the expected recovery before collecting pstore. Capture the old console immediately, before any second reboot. Leave existing pstore records intact.

```sh
adb devices -l
adb shell 'id; getprop ro.twrp.version; uname -r; ls -l /sys/fs/pstore'
adb exec-out cat /proc/sys/kernel/random/boot_id > "$trial/after.boot-id"
adb exec-out 'for f in /sys/fs/pstore/console-ramoops*; do
    [ -r "$f" ] || continue
    printf "\n--- %s ---\n" "$f"
    cat "$f" || exit 1
done' > "$trial/after.console"
grep -F -- "$marker" "$trial/after.console"
```

| Result | Interpretation |
| --- | --- |
| Live `dmesg` contains the marker, the boot ID changes, and `console-ramoops*` contains that same marker | The console record survived the tested reset and temporary recovery boot. This establishes a readback path for a future mainline diagnostic. |
| Live `dmesg` has the marker, but the new recovery has no console file or the marker is absent | The control is inconclusive about RAM survival. Check pstore registration, the actual reset path, record compatibility, and whether the circular buffer wrapped. |
| Recovery returned without a changed boot ID, or Android booted in between | The intended control did not run. Android can consume or overwrite records, so the result cannot be attributed to the TWRP-to-TWRP path. |

This procedure was prepared from offline evidence. No marker, reboot, recovery boot, or partition operation was performed during preparation.

## Downstream diagnostic boot target

`kas/addison-diagnostic.yaml` builds a separate temporary recovery reader for the XT1635-02. It uses Team Win's verified Linux `3.18.140-perf-gc33cd746d0a1-dirty` kernel and a Yocto-built RAM userspace. Keep using `kas/addison.yaml` for the Linux 6.18 prototype. [Team Win release and signature](https://dl.twrp.me/addison/twrp-3.7.0_9-0-addison.img.html)

- `meta-yoctophone-bsp` verifies the donor, preserves its gzip kernel, Android command line, legacy header fields and five QCDT board IDs, and disables internal eMMC and removable microSD by setting `/soc/sdhci@7824900` and `/soc/sdhci@7864900` to `disabled` in every packaged DTB. It generates and validates the final Android image in BitBake. [BSP boot image recipe](../layers/project/meta-yoctophone-bsp/recipes-bsp/addison-diagnostic-boot-image/addison-diagnostic-boot-image.bb)
- `meta-yoctophone-distro` builds a static arm64 BusyBox 1.37.0 with musl and an LZMA-compressed `newc` initramfs. The generic legacy init mounts RAM-backed and kernel virtual filesystems, mounts pstore read-only, and serves a root shell over `ttyGS0` using the Android gadget interface (`f_acm/acm_transports=tty`, `functions=acm`). It checks for MMC hosts, MTD and block devices before enabling USB and before starting each shell. A detected storage device prevents shell start, with exceptions for RAM disks and unbacked loop devices. Init remounts sysfs read-only after USB setup. The archive excludes TWRP recovery and ADB userspace. The static linking avoids Wrynose glibc's Linux 5.15 ABI floor. Actual execution on 3.18 remains part of hardware acceptance. [Legacy init](../layers/project/meta-yoctophone-distro/recipes-core/yoctophone-legacy-ram-init/files/init) · [Downstream Android gadget driver](https://raw.githubusercontent.com/LineageOS/android_kernel_motorola_msm8953/lineage-18.1/drivers/usb/gadget/android.c)

### Build and verify

From the repository root, place the signature-verified Team Win release at `build/addison-reference/twrp-3.7.0_9-0-addison.img`. The recipe pins its SHA-256 and rejects any mismatch. `ADDISON_DIAGNOSTIC_DONOR_DIR` can point to an existing verified local copy. BitBake creates both the ramdisk and boot image from the kas-pinned Wrynose inputs.

```sh
printf '%s  %s\n' \
    cb5553a397cdc405e2d43383d4faf25a5c271c1252271f695bad5660564afc61 \
    build/addison-reference/twrp-3.7.0_9-0-addison.img | sha256sum -c -
KAS_BUILD_DIR="$PWD/build/addison-diagnostic" kas build kas/addison-diagnostic.yaml

deploy=build/addison-diagnostic/tmp/deploy/images/addison
python3 layers/project/meta-yoctophone-bsp/recipes-bsp/addison-diagnostic-boot-image/files/addison-diagnostic-bootimg.py \
    --verify build/addison-reference/twrp-3.7.0_9-0-addison.img \
    "$deploy/yoctophone-addison-diagnostic-initramfs-addison.cpio.lzma" \
    "$deploy/addison-diagnostic-boot.img"
```

The standalone verification command uses host `lz4`, `dtc`, `fdtget` and `fdtput`. BitBake uses their pinned native recipes. The verifier checks the payload ID, compares the kernel bytes to the donor, and checks that reversing the two status changes produces the original canonical DTS for each board revision. Stock-loader relocation still needs a device test. The donor capture placed the initrd at `0x43600000` despite the header field `0x81000000`.

### Offline results

| Check | Result |
| --- | --- |
| Deployed boot image | 8,255,488 bytes. SHA-256 `b230b07279034f09fb671d66866a7e49957be17dc8ee4bcf56a58234b545252e`. |
| Header and kernel | Only the ramdisk length and recomputed SHA-1 payload ID differ in the legacy header. Page size is 2,048 bytes. Kernel, ramdisk, second-stage and tags address fields are `0x80008000`, `0x81000000`, `0x80f00000` and `0x80000100`. The gzip arm64 kernel is byte-identical to the verified donor, SHA-256 `25509c2666e42efd38ba8117ea26cde3ddb630084e2ea98b34a951ff7bcf536e`. |
| QCDT | Version 2, 318,050 bytes in the donor's 4 MiB LZ4 frame format. The five MSM 293 revision 0 entries retain the donor's board IDs and slots (`41/8100`, `41/82a0`, `42/8300`, `42/8400`, `43/8700`, hexadecimal). Each DTB differs from its donor tree only in the two SDHCI status properties. |
| Initramfs | 386,280 bytes in LZMA-alone format, down from the donor's 8,582,518-byte ramdisk. SHA-256 `bf927a35ad61eb4a34a5164652f353375ccc907b40dab7ecd08cf36ea4f0080b`. The archive contains executable `/init`, static AArch64 BusyBox with no ELF interpreter or shared-library dependency, and BusyBox applet links and metadata. No TWRP executables, ADB daemon or block-device nodes were present. |
| USB and storage | The donor's embedded configuration enables `RD_LZMA`, `USB_G_ANDROID`, `USB_F_ACM`, `USB_U_SERIAL`, `PSTORE_RAM` and `PSTORE_CONSOLE`. Host-side tests with mocked sysfs exercised ACM setup, read-only pstore, and refusal to start a shell when an MMC host, block device, MTD or backed loop was present. |

The original Linux 6.18 boot artifact retained its recorded SHA-256 `719132cb3aebcab68ffc596f3fcb8bcb956ba67a4fd99561e978cf12473c92a0`. A fresh kas build directory reran root filesystem creation and boot image packaging with the shared Yocto cache. Both the compressed initramfs and the boot image matched byte for byte. The local `build.log`, `validation.log` and `reproducibility.log` are under `build/addison-diagnostic/`.

```sh
KAS_BUILD_DIR="$PWD/build/addison-diagnostic-repeat" kas shell kas/addison-diagnostic.yaml \
    -c 'bitbake -C rootfs yoctophone-addison-diagnostic-initramfs && bitbake -C compile addison-diagnostic-boot-image'
deploy=tmp/deploy/images/addison
ramdisk=yoctophone-addison-diagnostic-initramfs-addison.cpio.lzma
cmp "build/addison-diagnostic/$deploy/$ramdisk" "build/addison-diagnostic-repeat/$deploy/$ramdisk" &&
    cmp "build/addison-diagnostic/$deploy/addison-diagnostic-boot.img" \
        "build/addison-diagnostic-repeat/$deploy/addison-diagnostic-boot.img"
```

### Hardware acceptance

Perform this test on the unlocked Addison with the microSD removed and a direct USB data cable to the host. The donor kernel still has USB host and storage drivers. Leave OTG and other USB peripherals disconnected. The ACM shell is unauthenticated root and intended for the attached test host only.

From the repository root, with the phone in bootloader Fastboot, identify the device and temporarily boot the diagnostic image.

```sh
fastboot devices
fastboot getvar product
fastboot boot build/addison-diagnostic/tmp/deploy/images/addison/addison-diagnostic-boot.img
```

1. Check that the host sees USB VID:PID `0525:a4a7` and a new `/dev/ttyACM*`. On Linux, use `picocom -b 115200 /dev/ttyACM0`, substituting the actual port. Press Enter. The expected banner is `Yoctophone downstream diagnostic shell`. Run the following in that shell before testing reset or persistence.

   ```sh
   id
   uname -r
   dmesg | grep -iE 'yoctophone diagnostic|ramoops|pstore'
   cat /proc/mounts /proc/partitions
   ls -l /sys/class/mmc_host /sys/class/mtd /sys/class/block
   for node in 7824900 7864900; do
       tr '\000' '\n' < "/sys/firmware/devicetree/base/soc/sdhci@$node/status"
   done
   ls -l /sys/fs/pstore
   ```

   Expect UID 0, the donor kernel release, both status values `disabled`, no MMC host, MTD, or persistent block device, and a read-only pstore mount. Any block entries should be RAM disks or unbacked loops. Stop the test if any storage device or partition mount appears. If ACM is absent, record USB enumeration and reset timing. A failed shell alone cannot distinguish kernel, initramfs and gadget failures.

2. Once storage and pstore checks pass, record the current boot ID and choose a new unique marker for the run. Confirm `/proc/sys/kernel/printk` shows a console threshold above 3. At the serial shell, write the marker and confirm it appears in the live log.

   ```sh
   cat /proc/sys/kernel/random/boot_id /proc/sys/kernel/printk
   marker=ADDISON_DIAGNOSTIC_CONSOLE_001
   printf '<3>%s\n' "$marker" > /dev/kmsg
   dmesg | grep -F "$marker"
   ```

3. Hold **Volume Down** before issuing `printf b > /proc/sysrq-trigger` in the serial shell and keep it held until the Fastboot screen appears. Use the same `fastboot boot` command above for the second leg. Reconnect to ACM, verify the boot ID changed and capture the preserved console before resetting again. Use the same marker value from step 2.

   ```sh
   cat /proc/sys/kernel/random/boot_id
   grep -F 'ADDISON_DIAGNOSTIC_CONSOLE_001' /sys/fs/pstore/console-ramoops*
   ```

   Finding the marker in `console-ramoops*` after a changed boot ID confirms persistent-console readback across that reset. If the file or marker is missing, record pstore registration and whether the handset entered Fastboot directly. A cold reset, an intervening Android boot, or an overwritten record can invalidate the result. Leave pstore records intact.

ACM, live storage suppression, loader handoff and persistent-console recovery are all pending hardware acceptance. No handset commands were issued for this implementation.

## Diagnostic hardware boot failure · 9 December 2026

The XT1635-02 accepted all 8,062 KiB of `addison-diagnostic-boot.img` and Fastboot reported `Booting OKAY`. USB disconnected at host monotonic timestamp `693219.570324`. Stock Android enumerated 42.8 seconds later and the diagnostic CDC ACM device never appeared. The original Team Win recovery previously booted on this handset. The transfer and USB disconnect establish that Fastboot accepted the temporary boot request. The failure stage and reset cause are unknown without a diagnostic kernel log.

### Unmodified donor reconstruction

The offline control used `unpack`, `BOOT_HEADER`, `image_id` and `pad` from the diagnostic BSP packer. It extracted all four payloads, rebuilt the legacy header with their measured lengths and a newly computed SHA-1 payload ID, and emitted fresh zero page padding. The reconstruction was **byte-identical** to the 16,451,584-byte Team Win image. `cmp` exited 0 and both SHA-256 digests were `cb5553a397cdc405e2d43383d4faf25a5c271c1252271f695bad5660564afc61`. There are no donor reconstruction differences to account for. Separately decoding the donor QCDT and re-encoding it with `lz4 -9 -B7` also reproduced the original compressed QCDT byte for byte. The original LZMA ramdisk and gzip kernel were treated as opaque bytes in this control. [Diagnostic packer](../layers/project/meta-yoctophone-bsp/recipes-bsp/addison-diagnostic-boot-image/files/addison-diagnostic-bootimg.py)

The local reconstruction, extracted payloads and comparison logs are under `build/addison-diagnostic-investigation/`. To reproduce the container control from the repository root:

```sh
python3 - <<'PY'
import runpy
from pathlib import Path

packer = runpy.run_path('layers/project/meta-yoctophone-bsp/recipes-bsp/addison-diagnostic-boot-image/files/addison-diagnostic-bootimg.py')
donor = Path('build/addison-reference/twrp-3.7.0_9-0-addison.img').read_bytes()
header, payloads = packer['unpack'](donor)
updated = list(header)
updated[1], updated[3], updated[5], updated[9] = map(len, payloads)
updated[-2] = packer['image_id'](payloads)
rebuilt = packer['pad'](packer['BOOT_HEADER'].pack(*updated))
rebuilt += b''.join(map(packer['pad'], payloads))
assert rebuilt == donor
PY
```

### Differences in the failed diagnostic image

| Area | Finding and significance |
| --- | --- |
| Boot container | Both use the same 2,048-byte pages, gzip arm64 kernel at file offset `0x800`, and ramdisk at `0x733000`. Kernel, ramdisk, second-stage and tags address fields remain `0x80008000`, `0x81000000`, `0x80f00000` and `0x80000100`. The second stage is empty and neither image has a trailer. Only the ramdisk-size field and payload ID differ in the header. The smaller ramdisk moves the QCDT from `0xf62800` to `0x791800`, exactly where legacy page alignment puts it. Both payload IDs validate. The no-change control tests serialization. The handset's handling of the new ramdisk length and QCDT offset remains unverified. |
| Ramdisk | Both are single LZMA-alone streams containing valid `newc` CPIO, using property byte `0x5d`, unknown-size sentinel `ffffffffffffffff`, a valid end of stream and no trailing compressed data. The diagnostic advertises a 16 MiB dictionary versus the donor's 8 MiB. Its compressed and expanded sizes are 386,280 and 925,184 bytes, versus 8,582,518 and 43,451,904 bytes. Embedded `CONFIG_BLK_DEV_INITRD=y` and `CONFIG_RD_LZMA=y` agree with the original's successful boot. The Linux 3.18 reference LZMA decoder can allocate the full advertised dictionary for a stream of unknown size, so the diagnostic may demand a larger contiguous allocation even with a smaller archive. No allocation failure has been observed. The donor `/init` is a static ARM64 executable. The diagnostic uses an executable `#!/bin/sh` script with a valid symlink to static ARM64 BusyBox, and the donor enables `CONFIG_BINFMT_SCRIPT`. Execution of that script on the actual kernel is still unobserved. [Linux 3.18 LZMA decoder](https://github.com/torvalds/linux/blob/v3.18/lib/decompress_unlzma.c) |
| Command line | The header and packaged DT boot arguments are identical between images. The header still lists `androidboot.bootdevice=7824900.sdhci`, which supplies Android boot-device metadata. The diagnostic init does not consume it and the packaged controller is disabled. Neither header overrides `rdinit`. The embedded `CONFIG_CMDLINE` is empty and Linux 3.18 normally selects `/init` from the initramfs. The failed boot's effective `/chosen/bootargs` is unavailable. [Linux 3.18 init selection](https://github.com/torvalds/linux/blob/v3.18/init/main.c) |
| Initrd placement | The working TWRP DT records `0x43600000–0x43e2f576` (exclusive end), exactly the donor's compressed length. If the stock loader kept the same start for the diagnostic, the expected end would be `0x4365e4e8`. This is a calculation. The header keeps the same nominal address and supplies the new length, while the actual placement and `/chosen` fixups for the failed boot are unknown. [Qualcomm LK fixup reference](https://android.googlesource.com/kernel/lk/+/9d6e28f24ba01e563d0b3801c6c6c95d756db623/platform/msm_shared/dev_tree.c#188) |
| QCDT and FDT layout | The table, five board IDs, per-DTB slot offsets and lengths, LZ4 frame descriptor, and 318,050-byte compressed length still match the donor. Semantically the only edits are the two SDHCI statuses. In binary form, each `fdtput` output also loses the donor's 1,024 zero bytes **inside** `fdt_totalsize`. The longer status values grow the structure by 16 bytes overall, and every DTB's `totalsize` falls by 1,008 bytes. The fixed QCDT slot still has padding outside that boundary. In a host libfdt test on P7, direct writes of the live memory banks and both initrd properties returned `FDT_ERR_NOSPACE` on the packed diagnostic DTB. They succeeded on the donor and on a diagnostic DTB reopened with 1,024 bytes of capacity. The captured working DTB is 251,951 bytes, 3,184 bytes larger than the packaged donor P7 DTB, so the stock loader already grows the donor somewhere in its fixup path. The risk from losing the initial slack depends on when the loader expands it. [Qualcomm LK fixup reference](https://android.googlesource.com/kernel/lk/+/9d6e28f24ba01e563d0b3801c6c6c95d756db623/platform/msm_shared/dev_tree.c#188) |

### Init can suppress USB before ACM setup

The exact donor binary has `CONFIG_ZRAM=y` and a built-in `zram.num_devices` parameter with initial value `1`. The published Motorola driver registers a block disk before userspace for each pre-created zram device. The diagnostic guard accepts `ram*` and unbacked `loop*`, so the RAM-only `/sys/class/block/zram0` takes the same fail-closed path as an unexpected persistent device. That stops init before its first gadget write. A host test using the shipped init confirmed the gadget stayed disabled when `zram0` was present. With the same fixture and no `zram0`, ACM setup continued. This gives a concrete explanation for USB silence if the kernel and init reached the guard. It does not account for the reset to Android by itself. [Motorola zram driver](https://raw.githubusercontent.com/LineageOS/android_kernel_motorola_msm8953/lineage-18.1/drivers/block/zram/zram_drv.c)

### Zram isolation experiment

The BSP target `addison-diagnostic-zram-boot-image` derives a separate image from the exact failed diagnostic image, whose SHA-256 it pins. It appends `zram.num_devices=0` to the boot header command line. The donor driver uses that value to skip creating the initial zram disk. The init storage guard and distro are unchanged.

Build and verify from the repository root.

```sh
KAS_BUILD_DIR="$PWD/build/addison-diagnostic" kas shell kas/addison-diagnostic.yaml \
    -c 'bitbake addison-diagnostic-zram-boot-image'
deploy=build/addison-diagnostic/tmp/deploy/images/addison
python3 layers/project/meta-yoctophone-bsp/recipes-bsp/addison-diagnostic-boot-image/files/addison-diagnostic-zram-bootimg.py \
    --verify "$deploy/addison-diagnostic-boot.img" "$deploy/addison-diagnostic-zram-boot.img"
```

Both images are 8,255,488 bytes. A full comparison found exactly 19 changed bytes at offsets `0xbe` through `0xd0`, where the option and its leading space replace zero padding in the legacy header. The kernel, LZMA ramdisk, QCDT, load fields and legacy SHA-1 payload ID match. Both SDHCI nodes still read `disabled` in all five DTBs. The new image SHA-256 is `afec2786688e47e782578a47248a76969dfa0b466089dbcb1664632a19b91369`. The local logs are `build/addison-diagnostic/zram-build.log` and `build/addison-diagnostic/zram-validation.log`.

For the hardware trial, remove the microSD card and use a direct USB data cable as in the [original acceptance test](#hardware-acceptance). From the repository root with Addison in bootloader Fastboot, use:

```sh
fastboot boot build/addison-diagnostic/tmp/deploy/images/addison/addison-diagnostic-zram-boot.img
```

If ACM appears, check `/proc/cmdline` for `zram.num_devices=0` and `/sys/class/block` for the absence of `zram0`, then complete the documented storage checks. ACM would establish that the current ramdisk compression and QCDT can boot this handset and support the zram guard as the reason for the earlier USB silence. Another silent return to Android would leave parameter delivery, loader fixups, kernel entry and other pre-ACM stages unresolved.

The operator reported that the zram-only image also returned to stock Android without an ACM device. No timings were supplied for that run. It is the baseline for the padding control below.

## DTB padding control · 9 December 2026

The control restored 1,024 bytes of capacity inside each FDT `totalsize` field using existing zero bytes in its QCDT slot. Reverting those five fields reproduces the decompressed zram-baseline QCDT byte for byte. The QCDT table, board IDs, offsets, frame descriptor and compressed length of 318,050 bytes all match. Updating the QCDT required a new legacy payload ID. The kernel, LZMA ramdisk, command line including `zram.num_devices=0`, load addresses and image length are identical to the zram-only control. Both SDHCI nodes remain disabled in all five DTBs. For each DTB, the three in-place libfdt writes for `/memory/reg` and the two initrd properties changed from `FDT_ERR_NOSPACE` to success in the host test. [Qualcomm LK fixup reference](https://android.googlesource.com/kernel/lk/+/9d6e28f24ba01e563d0b3801c6c6c95d756db623/platform/msm_shared/dev_tree.c#188)

The first hardware trial used the standalone BSP packer on the deployed zram image. The tested artifact is 8,255,488 bytes with SHA-256 `0e30d073cbed2949c0e34d6236a730cdac77bd251288ebae4dbb9ea1f76f175c`. The [Yocto build below](#yocto-deployment-and-warm-reboot-acceptance) reproduces it byte for byte.

```sh
trial=build/addison-diagnostic-investigation/hardware-dtpad
baseline=build/addison-diagnostic/tmp/deploy/images/addison/addison-diagnostic-zram-boot.img
packer=layers/project/meta-yoctophone-bsp/recipes-bsp/addison-diagnostic-boot-image/files/addison-diagnostic-dtpad-bootimg.py
mkdir -p "$trial"
python3 "$packer" "$baseline" "$trial/addison-diagnostic-dtpad-boot.img"
python3 "$packer" --verify "$baseline" "$trial/addison-diagnostic-dtpad-boot.img"
```

### Temporary boot and live results

Fastboot reported `product: addison`. The USB monitor was running before the boot command. `dmesg --follow-new` was denied by host permissions. `journalctl -k -f` had no readable kernel stream, and non-interactive `sudo` required a password. Kernel USB and tty uevents gave event timing, and the handset kernel log was read through ACM after enumeration. ADB saw no device once the diagnostic was running. Android-specific ADB checks were therefore inapplicable to this boot.

```sh
udevadm monitor --kernel --udev --property --subsystem-match=usb --subsystem-match=tty
# From another shell, with only the intended Addison in Fastboot.
fastboot getvar product
fastboot boot build/addison-diagnostic-investigation/hardware-dtpad/addison-diagnostic-dtpad-boot.img
```

| Observation | Result |
| --- | --- |
| Fastboot | Command issued at 10:52:53 CET. Reported 8,062 KiB sent in 0.207 s, `Booting OKAY` in 0.543 s, and 0.757 s total. |
| Kernel USB uevents | Fastboot `22b8:2e80` removed at `695792.524658`. Gadget `0525:a4a7` added at `695795.597556`, 3.073 s later. `ttyACM0` added at `695795.643526`, 3.119 s after removal. |
| Root shell and init | `/dev/ttyACM0` returned `uid=0 gid=0` and `3.18.140-perf-gc33cd746d0a1-dirty`. `/proc/cmdline` contained `zram.num_devices=0`. Donor kernel timestamps reported initramfs unpacking at 0.503 s, Yocto `/init` at 0.920 s and `legacy ACM ready` at 0.931 s. |
| Live loader fixups | Both expected memory banks appeared in `/sys/firmware/devicetree/base/memory/reg`. The live initrd was `0x43600000–0x4365e4e8`, exactly 386,280 bytes. This confirms relocation independently of the nominal header address `0x81000000`. |
| Live storage checks | Both SDHCI nodes read `disabled`. MMC host and MTD classes were empty. The block class listed only RAM disks and unbacked loops, with no `zram0`. `/proc/partitions` was empty and mounts were limited to `rootfs`, `tmpfs`, `proc`, read-only `sysfs` and read-only `pstore`. |
| Persistent console | The kernel registered ramoops at `0xef000000 + 0xc0000`. ACM could read the 253,686-byte `console-ramoops`, which contained the stock Android `3.18.71-perf-g0442dde1` kernel log. The controlled marker test followed in the same diagnostic session. |

The read-only shell checks used `id`, `uname -r`, `dmesg`, `/proc/cmdline`, `/proc/mounts`, `/proc/partitions`, `ls` in sysfs, `hexdump -C` on the live DT properties, and `wc` and `grep` on the existing pstore console. Host capture, validation and ACM transcripts are under `build/addison-diagnostic-investigation/hardware-dtpad/`.

Restoring internal FDT slack was sufficient to get a root shell from the previously silent zram baseline. The live fixups and host libfdt failures strongly implicate DTB growth during bootloader fixups. The exact failing call in Motorola's closed bootloader remains unknown. The successful image also establishes that the current LZMA initramfs and legacy ACM setup work together on this handset. The session ended with the diagnostic running and no storage writes commanded. The original TWRP image was not booted. The Linux 6.18 artifact retained its recorded checksum.

## Yocto deployment and warm-reboot acceptance

`kas/addison-diagnostic.yaml` now selects the BSP's `addison-diagnostic-dtpad-boot-image` recipe. It deploys the padded image after building the unpadded diagnostic and zram controls. `kas dump` confirmed the selected target. The build completed all 1,916 scheduled tasks with 1,900 already current. The deployed padding image is byte-identical to the first hardware-tested artifact and has the same SHA-256 `0e30d073cbed2949c0e34d6236a730cdac77bd251288ebae4dbb9ea1f76f175c`. Comparison with the zram control confirmed that the kernel, ramdisk, command line, load fields, and QCDT slot table match. Each DTB retains 1,024 bytes of internal fixup space and both SDHCI controllers are disabled. The Linux 6.18 artifact still matches its recorded SHA-256.

```sh
KAS_BUILD_DIR="$PWD/build/addison-diagnostic" kas build kas/addison-diagnostic.yaml
deploy=build/addison-diagnostic/tmp/deploy/images/addison
fastboot boot "$deploy/addison-diagnostic-dtpad-boot.img"
```

On 9 December 2026, the initial ACM session verified root access, both live SDHCI disables, no persistent block device or mount, and a read-only pstore mount. The console log level was `7`. A unique marker absent from the existing pstore console was written to `/dev/kmsg` with priority `3` and confirmed in live `dmesg`.

```sh
# In the diagnostic ACM shell. Choose a new marker for each run.
cat /proc/sys/kernel/random/boot_id /proc/sys/kernel/printk
marker=ADDISON_RAMOOPS_20261209T110441Z_F1B80695
printf '<3>%s\n' "$marker" > /dev/kmsg
dmesg | grep -F "$marker"
# Hold Volume Down before issuing the reset and release it at the Fastboot screen.
printf b > /proc/sysrq-trigger
```

The host monitor saw the diagnostic gadget disconnect at `701459.347545` and Fastboot enumerate at `701463.017658`, 3.670 seconds later. Fastboot identified `addison` and temporarily booted the Yocto-deployed image. It sent 8,062 KiB in 0.209 s and reported `Booting OKAY` in 0.547 s. After Fastboot disconnected, `/dev/ttyACM0` appeared in 3.208 seconds. No Android USB enumeration occurred between the two diagnostic boots.

The new boot ID was `1bd0c6dd-cb7a-465f-94ed-a6253c69a7ab`, replacing `ed23e907-9168-49ce-94a5-358dc45397db`. Root ACM readback found the exact original printk record, `[ 5629.007353,2] ADDISON_RAMOOPS_20261209T110441Z_F1B80695`, in the 143,238-byte `/sys/fs/pstore/console-ramoops`. The initial serial reads after re-enumeration timed out. Readback succeeded at 115200 baud after reasserting DTR/RTS and sending XON, without a second reset. The post-reboot shell again reported an empty `/proc/partitions` and a read-only pstore mount.

```sh
# In the second diagnostic ACM shell, using the original trial marker.
cat /proc/sys/kernel/random/boot_id
grep -aF 'ADDISON_RAMOOPS_20261209T110441Z_F1B80695' /sys/fs/pstore/console-ramoops*
```

This verifies console recovery across the tested warm-reset-to-Fastboot path on this XT1635-02. Cold power loss, other reboot paths, and Linux 6.18 ramoops compatibility remain untested. The handset was left in the diagnostic image. The procedure wrote only to the RAM kernel log and the SysRq interface. No partition operations were issued. Local build evidence is in `build/addison-diagnostic/dtpad-build.log`, with the USB and ACM transcripts and digest checks under `build/addison-diagnostic-investigation/warm-ramoops/`.

## Linux 6.18 padding-only control · 9 December 2026

The original Linux 6.18 boot image had five 40,929-byte FDTs in 40,960-byte QCDT slots. All 31 spare bytes were outside `fdt_totalsize`. On each original DTB, libfdt returned `FDT_ERR_NOSPACE` when asked to write the captured memory banks, boot arguments and two initrd properties in place. A 1 KiB offline-only control accommodated the memory and initrd fields, but a replay of the captured 1,027-byte NUL-terminated command line still failed on the mainline `/chosen` node. The mainline BSP now leaves 8 KiB inside `fdt_totalsize` after setting each board ID. All five DTBs accepted the captured memory banks and `/chosen` properties and children, with 3,950 bytes remaining in each. The replay used the mainline ramdisk's size and the loader address observed with the downstream diagnostic. The replay models observed changes and public LK fixups. Motorola's actual code and the live mainline DT remain unavailable. [Qualcomm LK fixup reference](https://android.googlesource.com/kernel/lk/+/9d6e28f24ba01e563d0b3801c6c6c95d756db623/platform/msm_shared/dev_tree.c#188)

```sh
KAS_BUILD_DIR="$PWD/build/addison" kas build kas/addison.yaml
fastboot boot build/addison/tmp/deploy/images/addison/addison-boot.img
```

BitBake rebuilt the packaging task. Against the original, the Linux 6.18 kernel, gzip initramfs, command line, load fields, board IDs and LZ4 descriptor were byte-identical. Only the internal FDT slack, QCDT slot sizes and offsets, compressed DT payload size and payload ID changed. The new image SHA-256 is `d04b6beea6b4e2c501c6325f4a113d02e4bcefc82e3939c72ee222a4fa8a9532`. The distro still mounts kernel and RAM filesystems only. Mainline `CONFIG_MMC`, `CONFIG_MTD`, `CONFIG_BLK_DEV` and `CONFIG_SCSI` remain disabled, and DWC3 is built for gadget mode.

The working 3.18 diagnostic was reset using `printf b > /proc/sysrq-trigger` while holding Volume Down. Fastboot identified `addison` and at 12:37:30 CET sent the 4,136 KiB mainline image in 0.108 s and reported `Booting OKAY` after 0.234 s. The host USB monitor recorded Fastboot disconnect at `702069.153235`. Stock Motorola USB `22b8:2e81` appeared at `702112.985534`, 43.832 s later, without a CDC ACM device in between. Read-only ADB confirmed stock kernel `3.18.71-perf-g0442dde1`, `ro.boot.bootreason=reboot`, denied access to `/sys/fs/pstore`, and found no `/proc/last_kmsg`. The padding-only image did not yield an execution witness. This result leaves the boot stage and reset source unresolved.

The original image, BitBake logs, offline comparison and USB/ADB transcript are under `build/addison-mainline-investigation/`.

### Linux 6.18 console-only ramoops control

`kas/addison-ramoops.yaml` enables the BSP's separate ramoops kernel fragment and DT patch. It splits the original no-map `0xef000000 + 0xc0000` reservation into `0xef000000 + 0x20000`, the console-only `0xef020000 + 0x40000` ramoops window, and `0xef060000 + 0x60000`. The Linux 6.18 backend starts a console-only buffer at the region base. That address and buffer length match the downstream console calculation and use the normal `ramoops` binding. The surrounding downstream dump and pmsg space stays reserved. The 3.18 image remains the reader. [Motorola ramoops driver](https://raw.githubusercontent.com/LineageOS/android_kernel_motorola_msm8953/lineage-18.1/fs/pstore/ram.c) · [Linux 6.18 ramoops implementation](https://github.com/torvalds/linux/blob/v6.18/fs/pstore/ram.c) · [Linux 6.18 DT binding](https://github.com/torvalds/linux/blob/v6.18/Documentation/devicetree/bindings/reserved-memory/ramoops.yaml)

```sh
KAS_BUILD_DIR="$PWD/build/addison-ramoops" kas build kas/addison-ramoops.yaml
fastboot boot build/addison-ramoops/tmp/deploy/images/addison/addison-boot.img
# From Fastboot after the trial, use the known storage-disabled reader.
fastboot boot build/addison-diagnostic/tmp/deploy/images/addison/addison-diagnostic-dtpad-boot.img
```

BitBake built Linux 6.18.59 and deployed an image with SHA-256 `a8c49905008d71f79144beb49ba5f450b9a2e6b8e8d90e7200b4aee3cc3ab9f8`. The resolved Kconfig delta enabled the pstore menu, built-in `PSTORE`, `PSTORE_CONSOLE`, `PSTORE_RAM` and Reed-Solomon dependencies. `PSTORE_BLK` and `PSTORE_PMSG` stayed disabled. All five DTBs retain 8 KiB of internal fixup space. Canonical DT comparison showed only the RAM reservation split, and the compressed initramfs, command line, addresses and LZ4 descriptor match the padding-only control. The expected kernel witness is `Linux version 6.18.59-yocto-standard` in the reader's `console-ramoops` or a live mainline ACM shell. The reader can only recover records if Linux 6.18 registered and wrote the console before reset, and the reset and bootloader preserved that window.

At 12:41:57 CET Fastboot sent the 4,150 KiB ramoops image and reported `Booting OKAY`. Fastboot disconnected at host monotonic time `702336.313082`. With Volume Down held, the handset came straight back to Fastboot at `702341.613196`, 5.300 seconds later. The host temporarily booted the verified storage-disabled 3.18 reader at 12:42:04. Its ACM port appeared at `702346.908591`, 3.322 seconds after the reader's Fastboot disconnect. No Android USB instance was observed between the two boots. The reader reported UID 0, the downstream kernel release and a read-only pstore mount. The 12,615-byte `console-ramoops` was captured without deleting it.

The preserved console contains `Linux version 6.18.59-yocto-standard` and identifies the Addison DT. At kernel time 0.095 s it registered ramoops at `0xef020000 + 0x40000`, demonstrating that the 3.18 reader can recover the mainline console. At 0.109 s the kernel took a synchronous external abort while registering the MSM8953 GPIO chip, then panicked at 0.110 s. This happened in PID 1 during kernel platform-device population, before the Yocto userspace `/init` and ACM setup. The panic's `Attempted to kill init` message refers to that kernel init task. The raw readback contains occasional corrupt characters, but the banner, fault location, call chain and fault instruction are independently identifiable from the recovered record and built `vmlinux`.

The faulting instruction at `msm_gpio_get_direction+0x3c` is the 32-bit read of the TLMM control register. The recovered offset `0x60000`, the 4 KiB per-pin stride and the GPIO index in `x19` (`0x60`) agree on GPIO 96 at physical address `0x01060000`. Gpiolib reads initial direction for each valid GPIO when registering a chip and skips entries marked invalid by `gpio-reserved-ranges`. The cause of the abort on GPIO 96 remains unverified. A narrowly scoped next experiment is to reserve only GPIO 96 in the Addison BSP DT and keep the ramoops reader available to detect the next stage. No GPIO workaround was applied in this run. [Linux 6.18 MSM8916-family pinctrl core](https://github.com/torvalds/linux/blob/v6.18/drivers/pinctrl/qcom/pinctrl-msm.c) · [MSM8953 pin groups](https://github.com/torvalds/linux/blob/v6.18/drivers/pinctrl/qcom/pinctrl-msm8953.c) · [Linux 6.18 gpiolib](https://github.com/torvalds/linux/blob/v6.18/drivers/gpio/gpiolib.c)

Linux 6.18 execution and cross-kernel ramoops recovery are confirmed. A live Linux 6.18 console remains unavailable. The handset was left running the 3.18 reader. No partitions were flashed, erased or mounted by the diagnostic procedures. The ramoops build, offline comparison, USB events and full serial capture are in `build/addison-mainline-investigation/`.

## Addison TLMM GPIO 96 isolation

The recovered Linux 6.18 trace points to `msm_gpio_get_direction+0x3c` during `gpiochip_add_data_with_key`. The built `vmlinux` disassembles that instruction as `ldr w0, [x0]`, the 32-bit TLMM GPIO control read. The recovered GPIO index in `x19` is `0x60` and the register offset in `x2` is `0x60000`. The mainline MSM8953 driver assigns `0x1000 * gpio` as the control offset, and the mainline and captured downstream DT both map TLMM at `0x01000000`. That places the abort at GPIO 96's control register, `0x01060000`. [Mainline MSM8953 pin groups](https://github.com/torvalds/linux/blob/v6.18/drivers/pinctrl/qcom/pinctrl-msm8953.c) · [Mainline Qualcomm pinctrl driver](https://github.com/torvalds/linux/blob/v6.18/drivers/pinctrl/qcom/pinctrl-msm.c)

Motorola's downstream GPIO chip supplies direction input/output operations but no `get_direction` callback. Its successful 3.18 boot therefore does not exercise the mainline registration-time direction read. The captured Addison DT lists no `gpio-reserved-ranges`. It routes the enabled FPC1020 fingerprint device through `/soc/spi@7af8000`, whose pinctrl states use GPIOs 96, 97 and 99 for SPI8 and describe GPIO 98 as the SPI8 chip select. The shared downstream pinctrl data also describes GPIO 96 as a possible WSA reset pin, but the captured DT's WSA reset states have no consumer phandle references. The synchronous abort establishes that the tested handoff makes GPIO 96 inaccessible to this Linux probe. Neither the trace nor the DT identifies the firmware component enforcing that restriction. [Motorola downstream pinctrl driver](https://raw.githubusercontent.com/LineageOS/android_kernel_motorola_msm8953/lineage-18.1/drivers/pinctrl/qcom/pinctrl-msm.c)

`gpio-reserved-ranges` takes start/count pairs. Linux 6.18 clears those lines in the GPIO chip's valid mask before iterating the direction callbacks. Upstream Motorola Potter includes `<96 4>` and Deen identifies that exact group as fingerprint SPI. Addison now excludes only the corresponding four-wire SPI group with `<96 4>` in the board's `&tlmm` node. GPIO 96 is the only member with an observed abort. The four-pin scope follows the captured wiring and upstream precedent. The change does not add Potter's unrelated reservations or alter the shared pinctrl driver. [Linux 6.18 GPIO binding](https://github.com/torvalds/linux/blob/v6.18/Documentation/devicetree/bindings/gpio/gpio.txt) · [Linux 6.18 gpiolib](https://github.com/torvalds/linux/blob/v6.18/drivers/gpio/gpiolib.c) · [Potter DT](https://github.com/torvalds/linux/blob/v6.18/arch/arm64/boot/dts/qcom/msm8953-motorola-potter.dts) · [Deen DT](https://linux.googlesource.com/linux/kernel/git/torvalds/linux/+/refs/heads/master/arch/arm64/boot/dts/qcom/msm8953-motorola-deen.dts)

The controlled build uses the archived kernel from the original ramoops boot image. A normal Yocto rebuild changed the kernel binary as well as the DTB, so the trial used the BSP's `ADDISON_BOOT_CONTROL_KERNEL` override to preserve the original kernel bytes. Both BitBake builds use the same DT source. The verified trial SHA-256 is `b5ddd8da6798f8b03dc394a3376fcf326af177fd9d584b2476435b98d657995d`. The kernel, ramdisk, command line, load fields, ramoops window, QCDT board IDs and LZ4 descriptor match the baseline. The GPIO reservation is the only semantic DT change in each of the five DTBs.

```sh
KAS_BUILD_DIR="$PWD/build/addison-ramoops" kas build kas/addison-ramoops.yaml
# For the exact comparison, the post-read conf points to the archived baseline Image.gz.
KAS_BUILD_DIR="$PWD/build/addison-ramoops" kas shell kas/addison-ramoops.yaml \
    -c 'bitbake -R ../../build/addison-tlmm-investigation/exact-control.conf addison-boot-image'
fastboot boot build/addison-ramoops/tmp/deploy/images/addison/addison-boot.img
```

The SPI8 trial entered Fastboot from the running 3.18 reader and sent the 4,150 KiB comparison image at 13:11:35 CET. The transfer took 0.109 s and `Booting OKAY` took 0.225 s. Fastboot disconnected at host monotonic time `704114.027616`. Stock Android USB returned at `704157.181797`, 43.154 s later, without an intervening ACM enumeration. Android denied direct access to pstore. After returning to Fastboot and temporarily booting the 3.18 reader, `console-ramoops` showed only the stock Android kernel `3.18.71-perf-g0442dde1`. The previously observed five-second return to Fastboot was not reproduced. The longer USB gap alone cannot identify how far the corrected kernel got or which device should be investigated next. Raw captures are in `build/addison-tlmm-investigation/spi8/`.

### Timed console capture

`kas/addison-timed-capture.yaml` adds an opt-in kernel diagnostic to the SPI8 and ramoops build. Once the RAM console registers, it schedules a 20-second delayed work item that emits a distinctive panic marker and requests a warm reboot after two seconds. This gives the host a chance to boot the 3.18 reader before stock Android uses the same RAM region. The existing diagnostic targets do not schedule the work. The timed target changes neither the DT nor the userspace and has no partition access. The timer requires the kernel to register ramoops and continue servicing workqueues. The warm reboot also depends on firmware support, so preserved output must be verified on the device.

```sh
KAS_BUILD_DIR="$PWD/build/addison-timed-capture" kas build kas/addison-timed-capture.yaml
fastboot boot build/addison-timed-capture/tmp/deploy/images/addison/addison-boot.img
```

BitBake completed the timed build. The image SHA-256 is `89a26fcdc92e0910200bd338c2bc158c6381b46ee84a9b66465034086f3601b2`. The compressed initramfs and QCDT match the exact SPI8 trial byte for byte. The command line and load addresses also match. MMC, MTD and block-device support remain disabled. The build and comparison logs are in `build/addison-tlmm-investigation/timed/`.

At 13:42:27 CET Fastboot sent the 4,152 KiB timed image and accepted the boot. It disconnected at `705965.947683` and returned to Fastboot after 5.501 s. No Android instance enumerated before the 3.18 reader booted. The reader recovered a Linux 6.18 console with the capture timer armed at 0.093 s. The timer never fired because another synchronous external abort occurred at 0.106 s. It was the same direction-read path and instruction, but now `x19=0x6f` and `x2=0x6f000` identify GPIO 111 at `0x0106f000`. This establishes that excluding the fingerprint group let registration advance beyond GPIO 96. GPIO 111 is separately reserved on upstream Potter. The next comparison extends the Addison range list by `<111 1>` only, using the archived timed kernel so the timer, DT changes already tested, ramoops and userspace stay fixed. [Potter DT](https://github.com/torvalds/linux/blob/v6.18/arch/arm64/boot/dts/qcom/msm8953-motorola-potter.dts)

```sh
KAS_BUILD_DIR="$PWD/build/addison-timed-capture" kas shell kas/addison-timed-capture.yaml \
    -c 'bitbake -R ../../build/addison-tlmm-investigation/timed-kernel.conf addison-boot-image'
fastboot boot build/addison-timed-capture/tmp/deploy/images/addison/addison-boot.img
```

The GPIO 111 image SHA-256 is `e3e1b9836eabc29c885a6cf36d5a35b5e85b3a87c27fb41de95b89bf2801120d`. The comparison verified `<111 1>` as the only semantic DT difference in all five variants, with byte-identical kernel and initramfs. The archived GPIO 111 image and validation log are under `build/addison-tlmm-investigation/gpio111/`.

At 13:45:23 CET, Fastboot sent the GPIO 111 image and reported `Booting OKAY`. The device disconnected from Fastboot at `706141.947282` and returned as Android at `706186.537922`, after 44.591 s without ACM. Direct pstore access remained unavailable. The read-only command `adb shell dumpsys dropbox --print SYSTEM_LAST_KMSG` retrieved Android's already saved kernel records. The entry at 13:12:26 preserved the earlier SPI8-only failure at GPIO 111. The new entry at 13:46:16 preserved the same direction-read abort with `x19=0x7e` and `x2=0x7e000`, now GPIO 126 at `0x0107e000`. The evidence shows further progress through the TLMM scan. The GPIO 126 trial adds only `<126 1>`. Potter already reserves GPIO 126, and Addison's downstream tree describes it for a disabled codec regulator. No other unused pins were excluded. [Potter DT](https://github.com/torvalds/linux/blob/v6.18/arch/arm64/boot/dts/qcom/msm8953-motorola-potter.dts)

The GPIO 126 image (`62b7311cc817ed525c50ada253102631b5fb591cb416f0775f04c764d54d9c2d`) kept the kernel, initramfs, command line and boot fields byte-identical to the GPIO 111 trial. At 13:49:26 CET Fastboot sent 4,152 KiB in 0.108 s and reported `Booting OKAY`. The host saw Fastboot disconnect at `706384.792408` and `ttyACM0` appear at `706386.493256`, 1.701 s later. The live shell returned `uid=0 gid=0` and `6.18.59-yocto-standard`. Kernel messages reported `initramfs entered` at 0.612 s and `CDC ACM bound to 7000000.usb` at 0.949 s. The block class was empty, the MMC host class was absent, and the mounted filesystems were rootfs, devtmpfs, proc, sysfs and configfs. This establishes that all three independently observed TLMM faults can be avoided with the Addison-only DT reservation list and that the existing USB gadget works on the handset. The serial transcript and verified image are under `build/addison-tlmm-investigation/gpio126/`.

The regular, non-timed image builds with `KAS_BUILD_DIR="$PWD/build/addison-ramoops" kas build kas/addison-ramoops.yaml`. Its SHA-256 is `de8389d9541aae655363789d4ad4529af670a15a0d21700e2f3c1796b0ea06fc`. The QCDT and initramfs match the successful GPIO 126 trial exactly. The regular kernel excludes the delayed capture code and keeps the console-only ramoops backend. The test form is `fastboot boot build/addison-ramoops/tmp/deploy/images/addison/addison-boot.img`. The timed image's ACM device remained enumerated after the capture window but a second shell read did not return. The timer or later reboot behavior was not verified from that port.

At 15:23:28 CET, Fastboot accepted the regular image and disconnected at host monotonic time `712027.439277`. No USB device appeared from Addison during the following 68-second capture, and ADB listed no handset. This build did not reproduce the timed image's live shell. The ordinary and timed builds have identical resolved kernel configurations and identical packaged DT and initramfs payloads, but different kernel bytes. The exact-kernel comparison (`c3843339784059b1123bfc71e5f62868a38ffb3051686e20550cc23b9bc8d04c`) swaps only the regular kernel payload for the archived non-timed ramoops kernel. It keeps the DT, initramfs, command line and boot addresses byte-identical to the regular test.

### Stable ACM and USB clock isolation

The archived non-timed comparison also stayed off USB after Fastboot accepted it at 15:26:38 CET. The 3.18 reader recovered its 6.18 console after the handset was returned to Fastboot. The log shows `gcc_usb30_master_clk` stuck at `on` during `clk_disable_unused` at 0.242 s, then stuck at `off` when DWC3 requested it. The Qualcomm DWC3 wrapper at `70f8800.usb` failed probe with `-16` (`EBUSY`) at 0.492 s. `/init` had already started, but later logged `no USB device controller appeared`. This identifies the failure before gadget setup and distinguishes it from the earlier TLMM aborts. The full log is `build/addison-tlmm-investigation/regular-control/late-ramoops.log`.

The next comparison changes only the legacy boot header command line by appending `clk_ignore_unused`, which skips the common-clock framework's unused-clock shutdown pass. All payloads and the legacy payload ID match the archived non-timed comparison byte for byte. The image is `build/addison-tlmm-investigation/clock/tested.img` with SHA-256 `83c525c2fc5f0cca1ff10f6ee9d6ca88f59c06168efe6456428d9e760ae8dcde`. `ADDISON_BOOT_KEEP_UNUSED_CLOCKS` is a diagnostic build option and defaults off. [Linux kernel parameters](https://docs.kernel.org/admin-guide/kernel-parameters.html)

At 15:30:48 CET the archived non-timed kernel with `clk_ignore_unused` booted to root ACM. `ttyACM0` appeared at `712468.335775`, 1.610 seconds after Fastboot disconnected. The live command line contained the option, `/init` logged ACM bound to `7000000.usb` at 0.880 s, and a second read-only command completed with UID 0 at 33.19 s of uptime. The block class was empty, the MMC host class was absent, and the mounted filesystems were rootfs, devtmpfs, proc, sysfs and configfs. The handset was left in this mainline RAM boot. No partitions were flashed, erased or mounted during the trial.

```sh
KAS_BUILD_DIR="$PWD/build/addison-ramoops" kas shell kas/addison-ramoops.yaml \
    -c 'bitbake -R ../../build/addison-tlmm-investigation/clock/control.conf addison-boot-image'
fastboot boot build/addison-tlmm-investigation/clock/tested.img
```

This confirms the unused-clock shutdown pass is involved in the observed USB failure on this boot. The option affects all clocks, so it remains opt-in for diagnostics. A targeted production clock or probe-order fix has not been tested.

## MSM8953 USB clock dependency

The failure starts before userspace gadget setup. The earlier ramoops record shows `gcc_usb30_master_clk` stuck at `on` during `clk_disable_unused`, then stuck at `off` when the deferred DWC3 probe requests clocks. The Qualcomm DWC3 wrapper returns `-EBUSY` and no UDC appears. Mainline MSM8953 GCC defines the USB master gate at `0x3f000` and the PCNOC USB3 AXI gate at `0x3f038` as siblings under `usb30_master_clk_src`. The mainline DT lists `cfg_noc`, `core`, then `iface`. The legacy wrapper enables them in DT order, so it can request the master before its AXI prerequisite. The USB GDSC is already marked always-on in this kernel. Keeping the domain powered does not supply the AXI gate dependency. [Linux 6.18 GCC](https://github.com/torvalds/linux/blob/v6.18/drivers/clk/qcom/gcc-msm8953.c) · [MSM8953 DT](https://github.com/torvalds/linux/blob/v6.18/arch/arm64/boot/dts/qcom/msm8953.dtsi) · [Legacy DWC3 wrapper](https://github.com/torvalds/linux/blob/v6.18/drivers/usb/dwc3/dwc3-qcom-legacy.c)

Motorola's downstream driver looks up the clocks by name. Its AHB2PHY bring-up and resume paths enable `iface_clk` before `core_clk`, and its suspend path shuts down the core first. The driver explicitly describes this as a state-machine dependency. The 2023 upstream proposal reproduced the issue and modeled the AXI gate as a parent. The clock maintainer advised retaining the actual parent and suggested keeping the AXI gate enabled as the simpler solution. The upstream source examined still lists the gates as siblings. [Motorola DWC3 driver](https://raw.githubusercontent.com/LineageOS/android_kernel_motorola_msm8953/lineage-18.1/drivers/usb/dwc3/dwc3-msm.c) · [Upstream proposal](https://lkml.iu.edu/2310.0/01305.html) · [Clock maintainer review](https://lkml.iu.edu/2310.2/10352.html)

The upstream MSM8953 PCNOC interconnect driver is already enabled in the Addison Linux 6.18 build. It acquires `pcnoc_usb3_axi`, enables it while programming QoS during probe, and releases it after that setup. The failing boot shows PCNOC still pending immediately before unused-clock cleanup. The legacy DWC3 wrapper also enables its clocks before setting up interconnects. Both paths leave a window in which the master's state machine may need the AXI gate. Reordering the DWC3 clock list can address the consumer's first enable. The unused-clock pass also needs the AXI gate when it shuts down a master gate inherited from firmware. [MSM8953 interconnect driver](https://github.com/torvalds/linux/blob/v6.18/drivers/interconnect/qcom/msm8953.c) · [Shared RPM interconnect probe](https://github.com/torvalds/linux/blob/v6.18/drivers/interconnect/qcom/icc-rpm.c) · [Legacy DWC3 wrapper](https://github.com/torvalds/linux/blob/v6.18/drivers/usb/dwc3/dwc3-qcom-legacy.c)

The BSP patch `0004-clk-qcom-gcc-msm8953-keep-usb-axi-branch-enabled.patch` marks only `gcc_pcnoc_usb3_axi_clk` critical. The common-clock framework enables the AXI branch at registration and keeps that reference for both the unused-clock pass and DWC3 probe. The actual parent and rate propagation stay intact. This is a clock-provider correction carried locally. The cost is keeping one gate on even when USB has no consumer. Idle power and suspend behavior outside this RAM-boot use case have not been measured. The global `clk_ignore_unused` override remains available only as a diagnostic fallback.

```sh
KAS_BUILD_DIR="$PWD/build/addison-clock-fix" kas build kas/addison-ramoops.yaml
fastboot boot build/addison-clock-fix/tmp/deploy/images/addison/addison-boot.img
```

BitBake completed the build with SHA-256 `fe7d1b7837b3bee77c7855e75c28a28f42f38eaedbb23f93b3ef3d8bcaffefe9`. The initramfs, QCDT, load fields, Kconfig and boot command line match the regular comparison. The only payload change is the clock fix in the compressed kernel. The last known-good [workaround image](../build/addison-tlmm-investigation/clock/tested.img) retains SHA-256 `83c525c2fc5f0cca1ff10f6ee9d6ca88f59c06168efe6456428d9e760ae8dcde`. The padded 3.18 reader retains SHA-256 `0e30d073cbed2949c0e34d6236a730cdac77bd251288ebae4dbb9ea1f76f175c`.

On 10 December 2026 the pinned kas build completed again with all 1,915 tasks current and the same deployed SHA-256. The resolved configuration disables MMC, MTD, block-device drivers, SCSI and the pstore block backend. It enables the RAM console and USB gadget support. The [image comparison](../build/addison-usb-clock/critical/recheck.log) verified all five bootloader DT variants and the deployed payloads against the archived controls.

Fastboot accepted the corrected image at 14:27:05 CET. The host registered `ttyACM0` 3.645 seconds after Fastboot disappeared. The live kernel reported `6.18.59-yocto-standard` without `clk_ignore_unused` in `/proc/cmdline`. It bound the CDC ACM gadget to `7000000.usb` at 2.816 seconds and reported neither the stuck USB master clock nor the DWC3 clock failure. Ramoops registered the console at `0xef020000 + 0x40000` and a read-only pstore mount exposed a 238,474-byte `console-ramoops-0`. Stock Android had booted between the workaround and fixed images, and the previous workaround marker was absent from that record. [Fastboot transcript](../build/addison-usb-clock/critical/hardware.log) · [USB events](../build/addison-usb-clock/critical/usb.log)

Six root ACM commands completed over 300.971 seconds on boot ID `796143ed-4967-486e-8eee-4412e1aca22d`. Uptime rose from 7.74 to 307.74 seconds and the UDC reported `configured` on every sample. Each check found no block, MMC or MTD devices and only kernel or RAM-backed mounts. The trial used a temporary RAM boot and issued no partition flash, erase or mount commands. [ACM acceptance transcript](../build/addison-usb-clock/critical/acm-acceptance.log)

At 309.854 seconds the fixed kernel logged `ADDISON_USB_CLOCK_FIXED_20261210T133215Z`. After a handset reset directly to Fastboot, the same verified image booted from RAM again at 14:33:11 CET. The new boot ID was `743fa14a-7cd4-496a-8161-b5311169d6f9`. The new kernel logged `Disabling unused clocks` at 0.538 seconds and bound ACM at 1.131 seconds. Its root ACM shell found the exact marker from the first boot in the 12,282-byte `console-ramoops-0` on a read-only pstore mount. The handset was left running the verified image. [Marker write](../build/addison-usb-clock/critical/fixed-marker.log) · [Second RAM boot](../build/addison-usb-clock/critical/persistence-boot.log) · [Ramoops readback](../build/addison-usb-clock/critical/persistence-acm.log)
