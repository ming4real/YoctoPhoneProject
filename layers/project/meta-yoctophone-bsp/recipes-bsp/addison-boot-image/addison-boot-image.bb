SUMMARY = "Motorola Addison legacy Android image for temporary RAM boot"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = "file://addison-bootimg.py"
S = "${UNPACKDIR}"

inherit deploy image-artifact-names nopackages python3native

COMPATIBLE_MACHINE = "^addison$"
PACKAGE_ARCH = "${MACHINE_ARCH}"
DEPENDS = "dtc-native lz4-native"

ADDISON_BOOT_BASENAME ?= "addison-boot"
ADDISON_ROOT_PARTLABEL ?= ""

DEPENDS:append = "${@' cpio-native gzip-native' if d.getVar('ADDISON_ROOT_PARTLABEL') else ''}"
do_compile[depends] = "virtual/kernel:do_deploy ${@d.getVar('INITRAMFS_IMAGE') + ':do_image_complete' if not d.getVar('ADDISON_ROOT_PARTLABEL') else ''}"
do_compile() {
    if [ -n "${ADDISON_ROOT_PARTLABEL}" ]; then
        # Motorola Fastboot expects a ramdisk payload. The empty archive
        # leaves root discovery and mounting to the kernel.
        cpio --quiet -o -H newc </dev/null > empty.cpio
        gzip -n -c empty.cpio > empty.cpio.gz
        set -- --root-partlabel "${ADDISON_ROOT_PARTLABEL}"
        ramdisk=empty.cpio.gz
    else
        set --
        ramdisk="${DEPLOY_DIR_IMAGE}/${INITRAMFS_IMAGE_NAME}.cpio.gz"
    fi

    nativepython3 ${UNPACKDIR}/addison-bootimg.py "$@" pack \
        ${DEPLOY_DIR_IMAGE}/Image.gz "$ramdisk" \
        ${DEPLOY_DIR_IMAGE}/msm8953-motorola-addison.dtb ${ADDISON_BOOT_BASENAME}.img
}

do_deploy() {
    install -m 0644 ${ADDISON_BOOT_BASENAME}.img addison-dt.img ${DEPLOYDIR}/
}
addtask deploy after do_compile before do_build
