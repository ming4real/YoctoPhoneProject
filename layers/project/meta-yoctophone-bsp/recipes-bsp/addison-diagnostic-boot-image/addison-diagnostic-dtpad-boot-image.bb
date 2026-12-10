SUMMARY = "Addison diagnostic control restoring donor DTB fixup space"
LICENSE = "MIT & GPL-2.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302 \
                    file://${COMMON_LICENSE_DIR}/GPL-2.0-only;md5=801f80980d171dd6425610833a22dbe6"

FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI = "file://addison-diagnostic-dtpad-bootimg.py file://addison-diagnostic-bootimg.py"
S = "${UNPACKDIR}"

inherit deploy nopackages python3native

COMPATIBLE_MACHINE = "^addison$"
COMPATIBLE_HOST = "aarch64.*-linux-musl"
PACKAGE_ARCH = "${MACHINE_ARCH}"
DEPENDS = "lz4-native"

do_compile[depends] = "addison-diagnostic-zram-boot-image:do_deploy"
do_compile() {
    nativepython3 "${UNPACKDIR}/addison-diagnostic-dtpad-bootimg.py" \
        "${DEPLOY_DIR_IMAGE}/addison-diagnostic-zram-boot.img" addison-diagnostic-dtpad-boot.img
}

do_deploy() {
    install -m 0644 addison-diagnostic-dtpad-boot.img ${DEPLOYDIR}/
}
addtask deploy after do_compile before do_build
