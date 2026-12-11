# Addison touchscreen

The XT1635-02 uses a Synaptics S3508 on BLSP1 QUP3 at I²C address `0x20`. The captured stock DT identifies the peripheral and low-active GPIO65 interrupt, with reset on GPIO64. The pinned kernel's Potter board uses mainline RMI4 I²C for a controller on the same bus, address and GPIOs. Addison uses the QUP adapter, RMI4 F12 and Linux evdev with the controller's native axis ranges. The kernel leaves the RMI firmware-update function disabled. The distro includes the existing meta-openembedded `evtest` package. [Stock DT capture](../addison-working.dts#L7188) · [Motorola touchscreen service guide](https://firmware.center/firmware/Motorola/XT1635-01%20Moto%20Z%20Play%20Droid%20%28Addison%2C%20Vertex%29/Service%20Docs/L3%20BB%20Troubleshooting%20Guide%20XT1635-01_XT1635-02_XT1635-03%20V1.0.pdf#page=57) · [Pinned Potter DT](https://github.com/torvalds/linux/blob/v6.18/arch/arm64/boot/dts/qcom/msm8953-motorola-potter.dts#L107)

GPIO32 enables the fixed 3.2 V regulator shared by the panel and touchscreen. Both drivers vote for it through the regulator framework. Touch VIO comes directly from PM8953 L6, while GPIO33 gates display VIO. The display driver uses the display-only gate to recognise firmware handoff and can release its VCI vote without turning off touch. This preserves the panel's reset, bias and DSI sequence. [Motorola display power and connector schematics](https://firmware.center/firmware/Motorola/Android/XT1635-01%20Moto%20Z%20Play%20Droid%20%28Addison%2C%20Vertex%29/Service%20Docs/L3%20Schematics%20XT1635-01%20V1.0.pdf#page=44)

## Reproduce the RAM test

Build the usual opt-in display image in the existing `build/addison-display` directory and RAM-boot it through stock Fastboot. Keep the `v0.2-display` image as fallback. Open the USB ACM root shell, identify the touchscreen event node in `/proc/bus/input/devices`, then run `evtest /dev/input/eventN` using its actual event number. [Build, boot and colour-bar procedure](addison-display-test.md)

Tap the four corners and centre in order with the handset upright. Check that the corresponding positions span the axes in the expected directions. Place a second finger while holding the first, move one contact and release the fingers separately. Check for two active tracking IDs in distinct slots, independent position updates and a tracking ID of `-1` on each release. Confirm that colour bars remain visible and ACM is responsive during input.

## Hardware evidence

The 11 December 2026 incremental Yocto build produced `addison-display-boot.img` with SHA-256 `95a92f7d9d49335b1e9965a82fd17b6b20734b4dc4f83558f610dcfe11900ff0`. A temporary Fastboot boot on the XT1635-02 registered `Synaptics s3508sga` at `/dev/input/event0` with firmware ID 2448448. QUP reported that DMA was unavailable and used its programmed-I/O fallback. `evtest` 1.36 advertised X 0–1079, Y 0–1919 and slots 0–9. [RAM boot](../build/addison-touch-evidence/acm-boot.log) · [evtest capabilities](../build/addison-touch-evidence/acceptance-start.log)

After a display disable and re-enable, the operator tapped the four corners and confirmed that the colour bars remained visible.

| Operator landmark | Reported X, Y |
| --- | --- |
| Top-left | 77, 98 |
| Top-right | 979, 101 |
| Bottom-left | 100, 1842 |
| Bottom-right | 1015, 1844 |

Two contacts near the centre used tracking IDs 4 and 5 in slots 0 and 1, starting at (762, 852) and (478, 944). Both slots reported position updates. They emitted separate tracking-ID releases at 35.017606 s and 35.850318 s. `BTN_TOUCH` returned to zero after the last release. [evtest trace](../build/addison-touch-evidence/evtest-events.log) · [Interpreted contacts](../build/addison-touch-evidence/evtest-summary.log)

The root ACM shell responded with the UDC configured. The final colour-bar modeset exited with status 0 and the CRTC inactive. The shared VCI regulator stayed enabled with one vote after the display bias provider turned off. [First power cycle](../build/addison-touch-evidence/edge-first-cycle.log) · [Final release and ACM check](../build/addison-touch-evidence/edge-release.log)

## Interrupt handling

The first image used the stock DT's level-low IRQ. Touch worked while the display was on. After display-off, the GPIO65 and QUP IRQ counters each rose by about 12,000 in one second with the F12 counter unchanged. Kernel-log reads stalled, while unplugging and reconnecting USB restored basic ACM interaction on the same boot.

The final DT uses the falling-edge IRQ from the pinned mainline Potter implementation. The GPIO65 and QUP counters stayed unchanged across a two-second idle sample after each display disable. Each disable logged a single `Failed to read irqs, code=-6`. Touch resumed after display re-enable and the final ACM and kernel-log commands completed. The cause of the one-shot read error and touch behaviour while the panel is blank remain unverified. [Level-trigger diagnostics](../build/addison-touch-evidence/dmesg-diagnostics.log) · [Falling-edge verification](../build/addison-touch-evidence/edge-release.log)

The Milestone 2 fallback is archived in the workspace at `build/addison-touch-evidence/milestone-2-addison-display-boot.img` with the original SHA-256 `8a953afbfdf2fccb3435647ccb3bcc5076a5ac5b9f39716b6ea33c8abfcf7683`. Both release tags remain available.
