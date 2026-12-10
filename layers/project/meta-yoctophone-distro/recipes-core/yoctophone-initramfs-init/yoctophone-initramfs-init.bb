SUMMARY = "Init and USB serial shell for the Yoctophone RAM environment"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = "file://init"
S = "${UNPACKDIR}"

inherit allarch

RDEPENDS:${PN} = "busybox"

do_install() {
    install -Dm0755 ${UNPACKDIR}/init ${D}/init
    install -d ${D}/dev ${D}/proc ${D}/sys
}

FILES:${PN} = "/init /dev /proc /sys"
