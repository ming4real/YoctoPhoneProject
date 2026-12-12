# Addison eMMC and Phosh

The persistent target uses the Milestone 3 Linux 6.18.59 display and touchscreen stack. It enables only the internal eMMC controller and builds in its block, GPT and ext4 support. The stock bootloader still loads the kernel with Fastboot. The kernel mounts the GPT partition named `system` as its root filesystem and starts systemd. The USB CDC ACM development console starts independently of the graphical session.

`kas/addison-system.yaml` selects the common system image. `kas/addison-phosh.yaml` adds the pinned Wrynose `meta-wayland` layer and the Phosh session. It runs the upstream `phosh-session` launcher under a non-root account on the local VT and selects Phoc's Pixman software renderer. The original `meta-phosh` layer lists Honister and its Phoc 0.9 recipe depends on Weston. The Wrynose recipes package Phosh and Phoc 0.54.0 and use wlroots. The project keeps the upstream practice of launching a PAM-backed systemd session without carrying the historical recipes. [Historical meta-phosh layer](https://layers.openembedded.org/layerindex/branch/master/layer/meta-phosh/) · [Wrynose Phoc recipe](https://layers.openembedded.org/layerindex/recipe/502040/) · [Layer boundary](adr-001-ram-boot-layer-boundary.md)

The Phosh configuration supplies the `mm-glib` build dependency missing from the pinned recipe. It excludes the separate Calls dialler and disables online accounts and web OAuth in Evolution Data Server. Phosh still builds against the calendar libraries. The UI configuration keeps these choices outside the common system and BSP.

## Partition choice

The connected XT1635-02 reported a 32 GB eMMC. The stock Fastboot partition table shows `system` at 1,327,104 KiB with a size of 4,194,304 KiB. `userdata` starts at 5,521,408 KiB. The deployment target is the existing `system` partition. The bootloader, GPT, `boot`, `recovery`, firmware, modem state, calibration and device-specific partitions remain outside it. The operator approved replacing only `system` for the development handset. [Local Fastboot partition log](../build/addison-system-evidence/fastboot-oem-partition.log)

## Build and deploy

From the repository root, use the existing build directory. Use `kas/addison-phosh.yaml:kas/local.yaml` in the workspace with shared downloads and sstate settings.

```sh
KAS_BUILD_DIR="$PWD/build/addison-display" kas build kas/addison-phosh.yaml
deploy=build/addison-display/tmp/deploy/images/addison
rootfs="$deploy/yoctophone-system-image-addison.rootfs.ext4"
boot="$deploy/addison-system-boot.img"
sha256sum "$rootfs" "$boot"
python3 layers/project/meta-yoctophone-bsp/recipes-bsp/addison-boot-image/files/addison-bootimg.py \
    --root-partlabel system inspect "$boot"
```

Keep the validated Milestone 3 image available before changing the build configuration. In this workspace it was copied to `build/addison-system-evidence/milestone-3-addison-display-boot.img` with SHA-256 `95a92f7d9d49335b1e9965a82fd17b6b20734b4dc4f83558f610dcfe11900ff0`. Use `fastboot boot` with that image for the storage-disabled recovery shell.

Enter the stock bootloader with Power + Volume Down. Check that the selected handset reports `addison` and that the partition table identifies the intended `system` partition. On an authorised target, flash only `system`. The kernel image is loaded temporarily on every boot for this milestone.

```sh
fastboot devices
fastboot getvar product
fastboot oem partition
fastboot -S 128M flash system "$rootfs"
fastboot boot "$boot"
```

## Verify the system

Connect to the host ACM port, normally `/dev/ttyACM0`, at 115200 baud. Check that PID 1 is systemd, root is ext4 on the eMMC `system` partition, and the USB console and Phosh services are active. Swipe or tap the Phosh overview and quick settings on the panel to verify touchscreen interaction. Record a small marker under `/var/lib`, sync, reset into Fastboot and load the same boot image again to verify persistence.

```sh
picocom --baud 115200 --flow n /dev/ttyACM0
```

```sh
id
cat /proc/1/comm /proc/cmdline
findmnt -no SOURCE,FSTYPE,OPTIONS /
lsblk -o NAME,PARTLABEL,SIZE,MOUNTPOINTS
systemctl is-active yoctophone-usb-acm.service yoctophone-phosh.service
journalctl -b -u yoctophone-phosh.service --no-pager
printf '%s\n' addison-phosh >/var/lib/yoctophone-m4-check
sync
```

After repeating the RAM kernel boot, check `cat /var/lib/yoctophone-m4-check` over ACM. The implementation uses the existing display-off IRQ handling and does not change the RMI controller firmware. [Known RMI display-off behaviour](addison-touchscreen.md#interrupt-handling)

## Bring-up results

The first ext4 image ended on a 1 KiB boundary within a 4 KiB sparse block. The Motorola bootloader rejected the first sparse transfer at preflash validation. Addison's persistent kas configuration now aligns the image to 4 KiB. Fastboot then accepted all four chunks for `system` and loaded the kernel from RAM.

The first eMMC boot produced no ACM port during the 30-second probe. The preserved Milestone 3 RAM image still booted after the flash and read the earlier boot's ramoops console. It showed the eMMC entering HS400 mode, Linux mounting `/dev/mmcblk0p53` read-write as ext4, and systemd 259.5 starting. A diagnostic boot with service messages forwarded to kmsg subsequently exposed ACM. Logind had already assigned the DRM card and Synaptics touchscreen to `seat0`, but systemd was still waiting for a DRM device unit that never activated. Removing that unnecessary dependency let Phoc start on the local VT and select the 1080 × 1920 DSI output through Pixman. Phosh then failed to build its keymap. The UI package explicitly installs `xkeyboard-config` for `libxkbcommon`. The system image uses journald as its log service so a diagnostic boot that forwards journal entries to kmsg does not create a feedback loop through BusyBox klogd. [First boot console](../build/addison-system-evidence/first-emmc-pstore.log) · [Session startup diagnosis](../build/addison-system-evidence/phosh-runtime-initial.log)

The original boot's USB gadget started at 121 seconds. The host probe now allows 180 seconds and waits for the root prompt before sending its command. One boot also hit a timeout in the per-user systemd manager, which blocked Phosh in PAM. On the same boot, the manager started after a restart. The CPU loop did not recur on a subsequent runtime test.

Debian Phosh and Phoc depend on the GNOME Shell and Mutter schema packages. The Yoctophone session installs their upstream GNOME 49 keybinding schemas and includes the SVG pixbuf loader and ISO language data used by the shell. Wayland tracing showed Phoc rejecting the Phosh home surface because it requested height zero with only bottom, left and right anchors. Phoc carries a compatibility patch for this request in its bundled wlroots. The pinned Yocto recipe builds against shared wlroots, so the optional Wayland integration applies the same patch there. [Debian Phosh packaging](https://salsa.debian.org/DebianOnMobile-team/phosh) · [Debian Phoc packaging](https://salsa.debian.org/DebianOnMobile-team/phoc) · [Wayland trace](../build/addison-system-evidence/phosh-protocol-trace.log)

With Phosh held back, ramoops showed repeated failures in `systemd-resolved.service`, ordered before `sysinit.target`. A RAM-only boot with just the resolver masked confirmed the root shell at 33.27 seconds and Phosh readiness at 94.20 seconds. The operator saw the Phosh interface and opened quick settings with a down swipe. ACM still answered at 154.52 seconds. The development image masks the resolver at image creation so the regular kernel boot can use the same service configuration. [Recovered systemd log](../build/addison-system-evidence/phosh-held-pstore.log) · [Phosh readiness](../build/addison-system-evidence/phosh-user-session-ready.log) · [ACM and display follow-up](../build/addison-system-evidence/phosh-resolver-masked-steady.log)

The final incremental kas build succeeded and Fastboot accepted all four chunks for `system`. The usual kernel image booted with `root=PARTLABEL=system` and mounted `/dev/mmcblk0p53` read-write. ACM answered at 36.31 and 137.04 seconds on boot `a7de89a3-c7e9-4066-805b-aba68f7a7599`. Phosh reported ready at 105.34 seconds. The operator confirmed that the Phosh home screen was visible and that a down swipe opened quick settings. The test established boot from the installed eMMC filesystem. It did not repeat the optional cross-reboot marker check. [Build](../build/addison-system-evidence/build-phosh-runtime-final.log) · [ACM and root mount](../build/addison-system-evidence/phosh-final-acm.log) · [Phosh readiness](../build/addison-system-evidence/phosh-final-ready.log)

| Final artifact | SHA-256 |
| --- | --- |
| `addison-system-boot.img` | `2fd5b989eda99ebae2bac90112c5e48cc79fdd640c1040fa514bffa4fbf0f8f4` |
| `yoctophone-system-image-addison.rootfs.ext4` | `23cdba047410945eb995e3889afe8255cac2fffec13e1b4529af32d3a1c4301c` |

## Limitations

The kernel still loads through the stock Fastboot boot command. Phoc renders with Pixman. The working test logged occasional DRM atomic commit retries and a delayed libinput event, so it establishes working touch and display without a performance claim. GPU acceleration, DNS and networking, telephony, audio, suspend and power management remain outside this milestone.
