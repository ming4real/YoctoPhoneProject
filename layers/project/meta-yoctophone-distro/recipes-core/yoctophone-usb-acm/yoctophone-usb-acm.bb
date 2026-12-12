SUMMARY = "Systemd USB ACM development console"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"
SRC_URI = "file://yoctophone-usb-acm.service file://yoctophone-acm-console.service file://setup-usb-acm"
S = "${UNPACKDIR}"

inherit systemd features_check

REQUIRED_DISTRO_FEATURES = "systemd"
SYSTEMD_SERVICE:${PN} = "yoctophone-usb-acm.service yoctophone-acm-console.service"
RDEPENDS:${PN} = "util-linux-agetty"

do_install() {
    install -Dm0755 ${UNPACKDIR}/setup-usb-acm ${D}${libexecdir}/setup-usb-acm
    install -Dm0644 ${UNPACKDIR}/yoctophone-usb-acm.service ${D}${systemd_system_unitdir}/yoctophone-usb-acm.service
    install -Dm0644 ${UNPACKDIR}/yoctophone-acm-console.service ${D}${systemd_system_unitdir}/yoctophone-acm-console.service
    sed -i -e 's|@LIBEXECDIR@|${libexecdir}|g' ${D}${systemd_system_unitdir}/yoctophone-usb-acm.service
}
