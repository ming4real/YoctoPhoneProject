# Yoctophone · Addison

## Project status

| Milestone | Reference | Validated scope |
| --- | --- | --- |
| 1 · Mainline bring-up | `v0.1-bringup` | Linux 6.18.59 RAM boot on the Motorola Moto Z Play XT1635-02 (`addison`), a USB CDC ACM root shell, and ramoops console recovery across the tested reset into Fastboot. |
| 2 · Native display | `v0.2-display` | Opt-in DRM/KMS scanout on the built-in panel. The operator confirmed colour bars before and after panel power cycles. Repeated atomic frame updates and three enable/disable cycles completed without MDP5 frame-completion timeouts, with ACM responsive. |
| 3 · Touchscreen | `a1feab1` | Synaptics S3508 via mainline RMI4 and evdev. Hardware testing confirmed colour bars, correct corner coordinates, independent two-finger updates and separate releases. The operator independently built, booted and passed the display and multitouch tests without Codex. |
| 4 · Persistent Phosh | `kas/addison-phosh.yaml` | The stock Fastboot boot command loads Linux. Yoctophone mounts ext4 on eMMC, starts Phosh, and provides a USB ACM root shell. The operator opened quick settings with a touchscreen swipe on the final image. |

Use `kas/addison.yaml` for the Milestone 1 baseline and `kas/addison-display.yaml` for the RAM-only display and touch image. The `v0.2-display` tag preserves the Milestone 2 display configuration. [Milestone 2 closeout](docs/addison-milestone-2.md) · [Display build and hardware procedure](docs/addison-display-test.md) · [Touchscreen implementation and evidence](docs/addison-touchscreen.md)

The opt-in `kas/addison-phosh.yaml` configuration loads the kernel through the stock bootloader and mounts the eMMC `system` partition as root. Deploying it replaces the Android `system` contents. [Build, deployment and recovery procedure](docs/addison-phosh.md)

## Build and manually validate Milestone 3

The operator independently built commit `a1feab1`, booted the resulting image from RAM on the XT1635-02 and confirmed that the display and multitouch tests passed.

From the repository root, build the display and touch image in the existing build directory.

```sh
KAS_BUILD_DIR="$PWD/build/addison-display" kas build kas/addison-display.yaml
```

If using the workspace's site cache settings, run `KAS_BUILD_DIR="$PWD/build/addison-display" kas build kas/addison-display.yaml:kas/local.yaml` instead.

Enter Fastboot with Power + Volume Down. Verify the product is `addison`, then boot the image temporarily from RAM.

```sh
fastboot devices
fastboot getvar product
fastboot boot build/addison-display/tmp/deploy/images/addison/addison-display-boot.img
```

On the host, connect to the assigned ACM port and press Enter. Substitute the current port if it changes after a reconnect.

```sh
picocom --baud 115200 --flow n /dev/ttyACM0
```

At the handset's ACM shell, run the colour-bar test in the background. The tested IDs were connector 34, CRTC 65 and primary plane 35. Check them in the `modetest` listing and substitute the current IDs if they differ.

```sh
id
modetest -M msm -c -p
mkdir -p /tmp
control=/tmp/addison-touch-bars
mkfifo "$control"
exec 3<>"$control"
modetest -M msm -a -F smpte -s 34@65:1080x1920-60 \
    -P 35@65:1080x1920@XR24 <&3 >/tmp/touch-bars.log 2>&1 &
bars_pid=$!
```

Leave the bars visible and run `evtest` in the same shell. Use the event node listed for `Synaptics s3508sga` if it differs from `event0`.

```sh
cat /proc/bus/input/devices
evtest /dev/input/event0
```

Tap the corners and centre, then move two fingers and lift them separately. Verify that the coordinates follow the tap locations and that each touch slot emits its own release. Press Ctrl-C to exit `evtest`. Clear the bars and check the ACM shell.

```sh
printf '\n' >&3
wait "$bars_pid"
exec 3>&-
rm "$control"
cat /tmp/touch-bars.log
id
```

One RMI interrupt-read error, `Failed to read irqs, code=-6`, remains at display-off in the recorded hardware tests. Touch worked again after display re-enable. [Interrupt handling evidence](docs/addison-touchscreen.md#interrupt-handling)

## Build the Milestone 1 image

Use a Linux host prepared for Yocto 6.0 Wrynose. The milestone was built on Debian 13 with kas 5.5, available via `pipx install kas==5.5`. Install `fastboot` and a serial terminal such as `picocom` on the machine connected to the phone. For optional host-side image inspection, install Python 3, `lz4`, and `device-tree-compiler`. [Wrynose host requirements](https://docs.yoctoproject.org/6.0/ref-manual/system-requirements.html) · [kas installation](https://kas.readthedocs.io/en/latest/userguide/getting-started.html)

From the repository root at `v0.1-bringup`, run:

```sh
KAS_BUILD_DIR="$PWD/build/addison" kas build kas/addison.yaml
deploy=build/addison/tmp/deploy/images/addison
sha256sum "$deploy/addison-boot.img"
python3 layers/project/meta-yoctophone-bsp/recipes-bsp/addison-boot-image/files/addison-bootimg.py \
    inspect "$deploy/addison-boot.img"
```

The build pins BitBake, OpenEmbedded and Linux stable source revisions. It fetches the pinned inputs on the first build. An optional `kas/local.yaml` can set site-specific download and sstate locations. To apply it, pass `kas/addison.yaml:kas/local.yaml` to `kas build`. The mainline build needs no recovery donor. [Source pins](kas/main.yaml) · [Kernel pin and patches](layers/project/meta-yoctophone-bsp/recipes-kernel/linux/linux-yocto_6.18.bbappend)

## Boot and check the milestone

Use Power + Volume Down to enter Fastboot. Connect the handset directly to a USB data port. With only the intended handset in Fastboot, check that `fastboot getvar product` reports `addison`, then boot the image temporarily.

```sh
fastboot devices
fastboot getvar product
fastboot boot build/addison/tmp/deploy/images/addison/addison-boot.img
```

Open the ACM port assigned by the host, usually `/dev/ttyACM0`, and press Enter. Use 115200 baud with flow control disabled. If the port is present but silent after a reset, reopen it to reassert DTR/RTS and send Ctrl-Q before pressing Enter.

```sh
picocom --baud 115200 --flow n /dev/ttyACM0
```

On the handset, confirm that `id` shows UID 0, the kernel release is `6.18.59-yocto-standard`, and the command line has no `clk_ignore_unused`. Check that the UDC is configured, the storage classes are absent or empty, and only kernel and RAM-backed filesystems are mounted.

```sh
id
uname -r
cat /proc/cmdline /proc/sys/kernel/random/boot_id /proc/uptime
cat /sys/class/udc/7000000.usb/state
ls -A /sys/class/block /sys/class/mmc_host /sys/class/mtd 2>/dev/null
cat /proc/mounts
dmesg | grep -E 'Disabling unused clocks|CDC ACM bound|ramoops:'
```

Repeat the uptime, boot ID and shell checks after five minutes. To verify persistence, write a unique priority-3 marker to `/dev/kmsg` with `printf '<3>%s\n' YOUR_UNIQUE_MARKER > /dev/kmsg`. Reset directly to Fastboot and RAM-boot the image again. Check for the marker using `mount -t pstore -o ro,nosuid,nodev,noexec pstore /sys/fs/pstore` and `grep -aF YOUR_UNIQUE_MARKER /sys/fs/pstore/console-ramoops*`. Booting Android between the trials can replace the record.

The hardware trial completed six root shell checks over 300.971 seconds on one boot. Storage stayed inaccessible, and a second RAM boot recovered the previous console marker from read-only pstore. The consolidated build used a separate build directory and reproduced the hardware-tested image byte for byte, with SHA-256 `fe7d1b7837b3bee77c7855e75c28a28f42f38eaedbb23f93b3ef3d8bcaffefe9`. The earlier `clk_ignore_unused` fallback is preserved in the original workspace at `build/addison-tlmm-investigation/clock/tested.img` with SHA-256 `83c525c2fc5f0cca1ff10f6ee9d6ca88f59c06168efe6456428d9e760ae8dcde`. [Bring-up evidence](docs/addison-linux-bringup.md#msm8953-usb-clock-dependency)

## Build and boot the diagnostic reader

Use this target to recover the console if mainline ACM fails. It repackages the Team Win kernel with a Yocto musl initramfs, disables both SDHCI controllers in every DTB, and exposes pstore read-only. Save the verified Team Win release as `build/addison-reference/twrp-3.7.0_9-0-addison.img`. [Team Win download](https://dl.twrp.me/addison/twrp-3.7.0_9-0-addison.img.html)

```sh
printf '%s  %s\n' \
    cb5553a397cdc405e2d43383d4faf25a5c271c1252271f695bad5660564afc61 \
    build/addison-reference/twrp-3.7.0_9-0-addison.img | sha256sum -c -
KAS_BUILD_DIR="$PWD/build/addison-diagnostic" kas build kas/addison-diagnostic.yaml
diagnostic=build/addison-diagnostic/tmp/deploy/images/addison/addison-diagnostic-dtpad-boot.img
sha256sum "$diagnostic"
fastboot getvar product
fastboot boot "$diagnostic"
```

The diagnostic rebuild reproduced the hardware-tested padded image byte for byte, with SHA-256 `0e30d073cbed2949c0e34d6236a730cdac77bd251288ebae4dbb9ea1f76f175c`. Use the same host ACM procedure. The diagnostic shell runs Linux `3.18.140-perf-gc33cd746d0a1-dirty`, and its init mounts `/sys/fs/pstore` read-only. [Diagnostic warm-reset evidence](docs/addison-linux-bringup.md#yocto-deployment-and-warm-reboot-acceptance)

## BSP limitations and upstream work

- **Board support** is limited to the tested XT1635-02, USB 2.0 peripheral mode and the opt-in display, touchscreen and internal eMMC paths. Five QCDT board tuples are packaged, with hardware evidence from one handset. USB host and role switching, suspend and idle power, other input devices, audio, radios and charging behavior remain unvalidated. The RAM-only targets exclude internal storage and microSD access. [Display limitations](docs/addison-milestone-2.md#remaining-limitations) · [Touchscreen limitations](docs/addison-touchscreen.md#interrupt-handling)
- **Addison DT and binding** describe PHY supplies, the USB switch, RAM reservations and GPIO exclusions for `<96 4>`, `<111 1>` and `<126 1>`. For upstream submission, split the binding and board DTS, run DT schema checks, and verify reservations against firmware behavior and additional board revisions. The precise source of the GPIO access faults is still unknown.
- **Console-only ramoops** uses the downstream-compatible window `0xef020000 + 0x40000`. Mainline-to-mainline and earlier mainline-to-3.18 console recovery were observed. Cold power loss and other reset paths remain unverified. Confirm the reservation layout across firmware variants before proposing the node upstream.
- **MSM8953 GCC** keeps `gcc_pcnoc_usb3_axi_clk` critical so the USB master gate can change state during both unused-clock cleanup and DWC3 probe. The patch preserves the clock topology and follows upstream review guidance. Reproduce the failure on another MSM8953 board and measure idle and suspend behavior before submitting the correction. [Upstream review](https://lkml.iu.edu/2310.2/10352.html)
- **Boot packaging** depends on Motorola's legacy Android/QCDT format and space inside each FDT for loader fixups. Mainline reserves 8 KiB per variant. The 3.18 reader restores 1 KiB of donor slack and disables zram pre-creation. These are local packaging changes tied to the tested bootloader and donor. Normal boot uses the stock bootloader's temporary `fastboot boot` path.

[Layer architecture](docs/adr-001-ram-boot-layer-boundary.md) · [Investigation and historical controls](docs/addison-linux-bringup.md) · [Display investigation](docs/addison-display-investigation.md) · [Opt-in display build and test](docs/addison-display-test.md)
