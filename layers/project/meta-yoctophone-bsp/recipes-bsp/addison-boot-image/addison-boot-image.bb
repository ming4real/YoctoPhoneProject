SUMMARY = "Motorola Addison legacy Android image for temporary RAM boot"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = "file://addison-bootimg.py"
S = "${UNPACKDIR}"

inherit deploy image-artifact-names nopackages python3native

COMPATIBLE_MACHINE = "^addison$"
PACKAGE_ARCH = "${MACHINE_ARCH}"
DEPENDS = "dtc-native lz4-native"

do_compile[depends] = "virtual/kernel:do_deploy ${INITRAMFS_IMAGE}:do_image_complete"
do_compile() {
    nativepython3 ${UNPACKDIR}/addison-bootimg.py pack \
        ${DEPLOY_DIR_IMAGE}/Image.gz \
        ${DEPLOY_DIR_IMAGE}/${INITRAMFS_IMAGE_NAME}.cpio.gz \
        ${DEPLOY_DIR_IMAGE}/msm8953-motorola-addison.dtb \
        addison-boot.img
}

do_deploy() {
    install -m 0644 addison-boot.img addison-dt.img ${DEPLOYDIR}/
}
addtask deploy after do_compile before do_build
