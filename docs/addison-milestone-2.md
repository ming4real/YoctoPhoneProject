# Milestone 2 · Addison native display

Closed on 11 December 2026 as `v0.2-display`. The tag includes the hardware-validated implementation at `079dbd3` and this closeout. Build the opt-in `kas/addison-display.yaml` target for the Motorola Moto Z Play XT1635-02. It deploys `addison-display-boot.img`, which boots temporarily with `fastboot boot`. The validated image has SHA-256 `8a953afbfdf2fccb3435647ccb3bcc5076a5ac5b9f39716b6ea33c8abfcf7683`. [Build and hardware procedure](addison-display-test.md)

## What passed

- The operator saw SMPTE colour bars at the panel's 1080 × 1920 mode before and after the power cycles. A seven-second atomic update run reported at least 60 framebuffer updates. Three normal enable/disable cycles each reached an active framebuffer with bias armed and returned to an inactive CRTC with the bias provider disabled. The kernel logged no MDP5 frame-completion timeout or panel power-sequence error on the final run.
- USB ACM remained responsive through the test and final modeset release. No storage devices were exposed, and pstore was mounted read-only. The Milestone 1 image retained its validated SHA-256 `fe7d1b7837b3bee77c7855e75c28a28f42f38eaedbb23f93b3ef3d8bcaffefe9`. The `v0.1-bringup` tag and downstream diagnostic reader remain available. [Runtime evidence and image digests](addison-display-test.md#mdp5-frame-completion)

## Engineering findings

- **The MSM8953 display pipeline was reusable.** Mainline MDP5, DSI0, the 14 nm PHY and Qualcomm IOMMU scan out a CPU-filled buffer to the Samsung SMD 549 command-mode AMOLED. The BSP supplies the board wiring, panel commands and PMIC configuration. The distro adds `modetest` to the RAM image and reuses the ACM init script. [Display investigation](addison-display-investigation.md) · [Layer boundary](adr-001-ram-boot-layer-boundary.md)
- **Bias has two panel-controlled paths.** ELON2 drives PMI8950 LAB/IBB over S-Wire. ELON1 requests the separate WLED-derived AVDD rail, with MPP3/DTEST2 providing the external PFET protection route. The pinned generic LAB/IBB enable path replaces S-Wire readiness with software enable, and the WLED backlight driver lacks the required AMOLED AVDD mode. Those source findings ruled out a device-tree-only solution. [Bias and sequencing evidence](addison-display-bias.md)
- **Frame completion must follow hardware kickoff.** The MSM commit path could wait before the first command-mode transfer, and a flush after encoder disable could re-arm a completion with no transfer in flight. The MDP5 correction starts the completion idle and re-arms it for active command-mode flushes. Submitted frames still wait on the hardware pingpong IRQ. [MDP5 analysis and runtime comparison](addison-display-test.md#mdp5-frame-completion)
- **Fastboot can hand off both panel logic gates high.** The final driver accepts the paired VCI/VIO state, preserves live S-Wire bias settings and takes responsibility for normal DCS shutdown. After the logic gates go low, the next enable uses the normal panel startup sequence. [Diagnostic and handoff evidence](addison-display-test.md#mdp5-frame-completion)

## Failed approaches and misleading signals

- The first opt-in image built with a manual panel interlock. It stopped before panel binding and yielded no powered display result. The first powered RAM image showed bars, but MDP5 still timed out on activation and release.
- Fixing MDP5 completion alone cleared the warnings and left the CRTC and framebuffer active, while the screen was black on that boot. The bias provider stayed disabled. A diagnostic build traced this to panel prepare returning `-EBUSY` because both logic gates were already high at Fastboot handoff. The final test combined the kernel log and bias-provider state with direct visual confirmation. [Test history](addison-display-test.md#hardware-test-record)

## Remaining limitations

- Hardware evidence covers one XT1635-02, one panel mode and the tested Fastboot path. The power cycles started after a firmware handoff. Startup after full power loss, other panel or board revisions, and long-duration display operation remain unverified. The reported `modetest` update rate measures the test loop. The milestone does not establish panel refresh performance or tear-free operation under load.
- VCI at the connector and rail discharge waveforms remain unmeasured. The AVDD software enable bit provides no physical rail measurement. Fault injection, including loss of DSI during shutdown, was outside the trial. The local driver retains logic power when shutdown cannot be confirmed. [Electrical uncertainties](addison-display-bias.md#source-evidence-and-measurements-still-needed)
- The panel and PMI8950 bias configuration are local BSP changes. A potential upstream submission would require reviewed bindings and regulator integration. The independent MDP5 completion change is a candidate for upstream review after validation on another command-mode MDP5 device. GPU rendering, touch, brightness controls beyond the fixed test setting, HBM, ESD recovery and suspend remain outside the milestone.
