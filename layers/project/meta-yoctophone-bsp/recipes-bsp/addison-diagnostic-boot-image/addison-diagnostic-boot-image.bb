SUMMARY = "Temporary storage-disabled Addison boot image using the TWRP kernel"
LICENSE = "MIT & GPL-2.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302 \
                    file://${COMMON_LICENSE_DIR}/GPL-2.0-only;md5=801f80980d171dd6425610833a22dbe6"

ADDISON_DIAGNOSTIC_DONOR_DIR ?= "${COREBASE}/../../../build/addison-reference"
ADDISON_DIAGNOSTIC_DONOR = "twrp-3.7.0_9-0-addison.img"
FILESEXTRAPATHS:prepend := "${ADDISON_DIAGNOSTIC_DONOR_DIR}:"
SRC_URI = "file://addison-diagnostic-bootimg.py file://${ADDISON_DIAGNOSTIC_DONOR}"
S = "${UNPACKDIR}"

inherit deploy image-artifact-names nopackages python3native

COMPATIBLE_MACHINE = "^addison$"
COMPATIBLE_HOST = "aarch64.*-linux-musl"
PACKAGE_ARCH = "${MACHINE_ARCH}"
DEPENDS = "dtc-native lz4-native"

do_compile[depends] = "${INITRAMFS_IMAGE}:do_image_complete"
do_compile() {
    nativepython3 ${UNPACKDIR}/addison-diagnostic-bootimg.py \
        "${UNPACKDIR}/${ADDISON_DIAGNOSTIC_DONOR}" \
        "${DEPLOY_DIR_IMAGE}/${INITRAMFS_IMAGE_NAME}.cpio.lzma" \
        addison-diagnostic-boot.img
}

do_deploy() {
    install -m 0644 addison-diagnostic-boot.img ${DEPLOYDIR}/
}
addtask deploy after do_compile before do_build
