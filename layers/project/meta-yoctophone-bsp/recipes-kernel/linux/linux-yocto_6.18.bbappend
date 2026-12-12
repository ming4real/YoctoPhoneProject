FILESEXTRAPATHS:prepend:addison := "${THISDIR}/files:"

COMPATIBLE_MACHINE:addison = "^addison$"
KMACHINE:addison = "addison"
KBRANCH:addison = "linux-6.18.y"
KMETA:addison = ""
KERNEL_FEATURES:addison = ""
KERNEL_EXTRA_FEATURES:addison = ""
KERNEL_FEATURES:remove:addison = "features/scsi/scsi-debug.scc features/nf_tables/nft_test.scc \
                                  features/gpio/mockup.scc features/gpio/sim.scc \
                                  features/net/team/team.scc cgl/cfg/net/l2tp.scc"
KCONFIG_MODE:addison = "allnoconfig"

# Use the upstream stable commit also used by OE-Core's devupstream variant.
SRCREV_machine:addison = "1253a6aa5d104312bf0992afacc15220ae35bdf9"
SRCREV_FORMAT:addison = "machine"
SRC_URI:addison = "git://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git;name=machine;branch=${KBRANCH};protocol=https \
                   file://defconfig \
                   file://0001-arm64-dts-qcom-add-Motorola-Addison.patch \
                   file://0004-clk-qcom-gcc-msm8953-keep-usb-axi-branch-enabled.patch \
                   file://0002-arm64-dts-qcom-add-Addison-ramoops-console.patch \
                   file://addison-ramoops.cfg \
                   "

ADDISON_DISPLAY ?= "0"
SRC_URI:append:addison = "${@bb.utils.contains('ADDISON_DISPLAY', '1', ' file://0005-addison-add-opt-in-amoled-display.patch file://0006-drm-msm-mdp5-track-only-in-flight-command-frames.patch file://0007-addison-enable-synaptics-rmi4-touch.patch file://addison-display.cfg', '', d)}"

ADDISON_EMMC ?= "0"
SRC_URI:append:addison = "${@bb.utils.contains('ADDISON_EMMC', '1', ' file://0008-arm64-dts-qcom-enable-addison-emmc.patch file://addison-system.cfg', '', d)}"
