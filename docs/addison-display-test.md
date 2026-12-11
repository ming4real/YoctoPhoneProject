# Addison RAM display test

`kas/addison-display.yaml` selects a separate Linux 6.18 RAM image and a display-test initramfs. The BSP supplies the Addison panel and PMI8950 AMOLED bias profile, using the existing MSM8953 MDP5, DSI0, 14 nm PHY, Qualcomm IOMMU and SPMI pinctrl drivers. The distro adds `libdrm-tests` to the existing BusyBox and USB ACM environment. The mainline and downstream diagnostic targets retain their original selection. [Display source comparison](addison-display-investigation.md) · [PMIC and sequencing evidence](addison-display-bias.md) · [Layer boundary](adr-001-ram-boot-layer-boundary.md)

## Power sequencing and fault handling

DRM powers the panel on the first modeset. The PMIC keeps panel control of the bias rails, the vendor AVDD trim path, discharge settings and short-circuit protection. The driver checks for active outputs before arming the bias and retains logic power if a DSI sleep command or the bias-off check fails. The software AVDD enable bit is a veto and provides no rail-voltage measurement. Check the kernel log after the modeset and after exit. [PMIC and sequencing evidence](addison-display-bias.md)

## Build and inspect the opt-in image

From the repository root, use a dedicated build directory. The optional site cache file can be appended as `kas/addison-display.yaml:kas/local.yaml`.

```sh
KAS_BUILD_DIR="$PWD/build/addison-display" kas build kas/addison-display.yaml
deploy=build/addison-display/tmp/deploy/images/addison
sha256sum "$deploy/addison-display-boot.img"
python3 layers/project/meta-yoctophone-bsp/recipes-bsp/addison-boot-image/files/addison-bootimg.py \
    inspect "$deploy/addison-display-boot.img"
gzip -dc "$deploy/yoctophone-display-initramfs-addison.cpio.gz" | cpio -it | grep 'usr/bin/modetest'
```

## Build verification

The 10 December 2026 Yocto build produced a 4,919,296-byte `addison-display-boot.img` with SHA-256 `96bbe1a137decb8b12ff44e027d1b2ded0448366dd5126c2252ded1676bf3f71`. The legacy boot header and all five QCDT entries passed inspection. The packaged ramdisk contains `modetest` 2.4.131 and the byte-identical Milestone 1 USB ACM init script. The display kernel keeps USB gadget ACM and ramoops enabled, and MMC, MTD, SCSI and block-device drivers disabled. The DT retains USB peripheral mode and the ramoops address and size.

A separate rebuild of `kas/addison.yaml` reproduced the hardware-tested Milestone 1 boot image byte for byte with SHA-256 `fe7d1b7837b3bee77c7855e75c28a28f42f38eaedbb23f93b3ef3d8bcaffefe9`. These build checks preceded the hardware trial below.

The 11 December 2026 incremental Yocto build retained that digest before the experimental panel interlock was removed.

## Hardware acceptance procedure

1. Verify `fastboot getvar product` reports `addison` and run `fastboot boot "$deploy/addison-display-boot.img"`. Keep the Milestone 1 RAM image available as the fallback.
2. Connect to the ACM root shell. Record the boot ID, uptime and kernel log, and check storage isolation. Run `modetest -M msm -c -p` to enumerate the panel and identify a compatible CRTC and primary plane. [Milestone 1 console and storage checks](../README.md#boot-and-check-the-milestone)
3. Set `connector`, `crtc` and `plane` to the DRM object IDs reported by `modetest`. The plane must support `XR24`. Use a RAM FIFO to keep the SMPTE test running while issuing ACM commands in the same shell.

   ```sh
   mkdir -p /tmp
   control=/tmp/addison-modetest.control
   mkfifo "$control"
   exec 3<>"$control"
   modetest -M msm -a -F smpte -s "$connector@$crtc:1080x1920-60" \
       -P "$plane@$crtc:1080x1920@XR24" <&3 >/tmp/addison-modetest.log 2>&1 &
   test_pid=$!
   id
   cat /proc/uptime /proc/sys/kernel/random/boot_id
   ```

4. Check for stable visible bars on the panel and repeat `id` and the uptime and boot-ID checks over ACM. Send a newline with `printf '\n' >&3` and run `wait "$test_pid"` to release the modeset. Close the FIFO with `exec 3>&-`. Capture `/tmp/addison-modetest.log` and `dmesg`. A connector listing or successful atomic commit alone does not establish that the panel showed the pattern.

## Hardware test record

The initial powered trial on 11 December 2026 removed the experimental panel interlock and used normal DRM callbacks. Yocto built `addison-display-boot.img` with SHA-256 `f3f5476f4bc9a89eaab2fa0a9908f3a68e42956e66627ab80f6125879faf9d9d`. Fastboot accepted it as a temporary RAM boot. Linux `6.18.59-yocto-standard` bound USB ACM, registered the ramoops console and enumerated the panel as DSI-1 at 1080 × 1920 and 60 Hz. The first test command found that `/tmp` was absent. Creating it in RAM let the FIFO and modeset run.

The operator confirmed stable, distinct colours as the SMPTE framebuffer was active on connector 34, CRTC 65 and primary plane 35. The root ACM shell responded from uptime 39.71 s to 115.84 s on boot ID `ca3769ae-61e4-4aee-b3bf-f628956288f9`. The UDC stayed configured, no storage devices were exposed and pstore was mounted read-only. The normal `modetest` exit returned 0 and left CRTC 65 inactive. MDP5 logged one `pp done time out` on activation and one on release. The log showed no panel sleep or bias-off failure. This trial establishes the static pattern and ACM result. The follow-up below resolves the frame-completion timeout. Milestone 1 retained the validated digest above. [Active CRTC](../build/addison-display-evidence/acm-display-active.log) · [ACM and pstore](../build/addison-display-evidence/acm-display-soak.log) · [Modeset release](../build/addison-display-evidence/acm-display-shutdown.log)

### MDP5 frame completion

The control image reproduced `pp done time out, lm=0` on display disable and re-enable, while its bounded atomic flip loop still completed a 60-update batch. The shared MSM atomic commit path calls `wait_flush` before submitting the new state and again afterward. MDP5 initialized the command-mode completion as unsignalled, so the first wait could block before any `CTL_START`. The plane flush also re-armed the completion for inactive CRTCs after the encoder had stopped. Motorola's MSM8953 driver increments its in-flight count on kickoff and waits for that count to drain through the pingpong IRQ. The Qualcomm command-mode reference uses the same accounting. The BSP fix starts MDP5's completion in the idle state and re-arms it only for an active command-mode plane flush. Active submissions still wait for the real hardware IRQ with the original timeout. The DSI commands, tear-check settings and PMIC sequence are unchanged. [Motorola command-mode driver](https://github.com/LineageOS/android_kernel_motorola_msm8953/blob/629b9eacacdc1f8fb9740e7ee927429d61a9c2b2/drivers/video/msm/mdss/mdss_mdp_intf_cmd.c#L1900) · [Qualcomm command-mode reference](https://android.googlesource.com/kernel/msm/+/3a9ea3d5335330e66dc313253c055442c9db7b8e/drivers/video/fbdev/msm/mdss_mdp_intf_cmd.c) · [MDP5 tear-check history](https://lkml.rescloud.iu.edu/2104.0/05560.html)

A first image with the completion fix, SHA-256 `0a4002302d084c7c215c60aec93b6b4ed38d44e82c7cb325c69c582b2e84baf0`, booted with Fastboot on 11 December 2026. A seven-second `modetest -a -v` run completed at least 180 atomic framebuffer updates. It reported three 60-update batches at 29.08, 30.04 and 30.04 Hz. This measures the test loop, not panel refresh. Three subsequent normal modesets each reached an active 1080 × 1920 framebuffer, exited with status 0 and returned the CRTC to inactive. The full kernel log contained no frame-completion timeout. Root ACM remained responsive on boot `fc031e69-96b1-4372-9cf4-a157085d369e`, storage devices remained absent and pstore was mounted read-only. The Milestone 1 and prior colour-bar images retain their recorded hashes. [Control cycles](../build/addison-display-evidence/pp-baseline-cycles.log) · [Fixed RAM boot](../build/addison-display-evidence/pp-fixed-fastboot-and-probe.log) · [Repeated updates](../build/addison-display-evidence/pp-fixed-flips.log) · [Verified display cycles](../build/addison-display-evidence/pp-fixed-verified-cycles.log) · [Fixed kernel log](../build/addison-display-evidence/pp-fixed-final-kernel.log)

The operator reported a black screen on that first image even though the CRTC and framebuffer were active. The bias provider stayed disabled and its three short-circuit IRQ counters stayed at zero. A diagnostic RAM image then reported `-EBUSY` from panel prepare, with VCI and VIO already asserted by Fastboot. The panel now accepts the paired firmware logic gates. It reuses active S-Wire bias without programming live PMIC settings, then takes responsibility for normal DCS shutdown. After the logic gates go low, the next enable uses the normal panel startup path. [Diagnostic modeset](../build/addison-display-evidence/pp-diagnostic-panel.log) · [Motorola splash reset handling](https://github.com/LineageOS/android_kernel_motorola_msm8953/blob/629b9eacacdc1f8fb9740e7ee927429d61a9c2b2/drivers/video/msm/mdss/mdss_dsi_panel.c#L429)

The final RAM image has SHA-256 `8a953afbfdf2fccb3435647ccb3bcc5076a5ac5b9f39716b6ea33c8abfcf7683`. On boot `4e11ce2e-4137-47bb-b8fc-c8c6632984c7`, the operator confirmed colour bars on the first modeset and again after the power cycles. Three normal modesets each reached an active framebuffer with bias armed, then exited with status 0 and left the CRTC inactive and the bias provider disabled. A seven-second flip loop reported a complete 60-update batch at 17.18 Hz. The full kernel log contained no frame-completion timeout or panel power-sequence error. ACM remained responsive and the final pattern exited normally. Storage devices stayed absent and pstore was mounted read-only. [Final Fastboot log](../build/addison-display-evidence/pp-handoff-fastboot.log) · [Display cycles](../build/addison-display-evidence/pp-handoff-verified-cycles.log) · [Frame updates](../build/addison-display-evidence/pp-handoff-flips.log) · [Kernel log](../build/addison-display-evidence/pp-handoff-final-kernel.log) · [Final release](../build/addison-display-evidence/pp-handoff-final-release.log)

To reproduce the update test, boot the opt-in image and use the connector, CRTC and primary plane IDs from the static test. The atomic flip loop runs until stopped. Terminate it after seven seconds, then run the ordinary FIFO-based modeset three times and verify that the CRTC becomes active and returns to inactive each time.

```sh
modetest -M msm -a -v -F smpte -s "$connector@$crtc:1080x1920-60" \
    -P "$plane@$crtc:1080x1920@XR24" </dev/null >/tmp/addison-flips.log 2>&1 &
flip_pid=$!
sleep 7
kill "$flip_pid"
wait "$flip_pid"
cat /tmp/addison-flips.log
dmesg | grep -Ei 'pp done time out|vblank.*timed out'
```
