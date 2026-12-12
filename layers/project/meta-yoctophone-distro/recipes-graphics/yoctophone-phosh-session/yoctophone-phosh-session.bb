SUMMARY = "Yoctophone Phosh session on the local seat"
LICENSE = "MIT & GPL-2.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302 \
                    file://COPYING;md5=b234ee4d69f5fce4486a80fdaf4a4263 \
                    file://${UNPACKDIR}/mutter-49.1/COPYING;md5=b234ee4d69f5fce4486a80fdaf4a4263"
SRC_URI = "file://yoctophone-phosh.service file://yoctophone-phosh.pam \
           https://download.gnome.org/sources/gnome-shell/49/gnome-shell-49.1.tar.xz;name=gnome-shell \
           https://download.gnome.org/sources/mutter/49/mutter-49.1.tar.xz;name=mutter"
SRC_URI[gnome-shell.sha256sum] = "b42d073189e400af94fc39daebabe5a367bb0f6cf784ec5ce951687595efbceb"
SRC_URI[mutter.sha256sum] = "2b7ccc7266518e098f8996534ebe3e95ce5e7ca2322478f9de96330e7a14c7cb"
S = "${UNPACKDIR}/gnome-shell-49.1"

inherit systemd useradd features_check gsettings

REQUIRED_DISTRO_FEATURES = "systemd pam wayland"
SYSTEMD_SERVICE:${PN} = "yoctophone-phosh.service"
USERADD_PACKAGES = "${PN}"
USERADD_PARAM:${PN} = "--create-home --shell /bin/sh --user-group yoctophone"
RDEPENDS:${PN} = "phosh phoc dbus gnome-settings-daemon adwaita-icon-theme ttf-dejavu-sans \
                  xkeyboard-config iso-codes librsvg-gtk"

install_keybindings_schema() {
    schema_id=$1
    {
        printf '%s\n' '<schemalist>'
        sed -n "/<schema id=\"$schema_id\" /,/<\\/schema>/{s/@GETTEXT_PACKAGE@/gnome-shell/g;p;}" "$2"
        printf '%s\n' '</schemalist>'
    } > "${D}${datadir}/glib-2.0/schemas/$schema_id.gschema.xml"
}

do_install() {
    install -Dm0644 ${UNPACKDIR}/yoctophone-phosh.service ${D}${systemd_system_unitdir}/yoctophone-phosh.service
    install -Dm0644 ${UNPACKDIR}/yoctophone-phosh.pam ${D}${sysconfdir}/pam.d/yoctophone-phosh

    # Match the schema data supplied by gnome-shell-common and mutter-common on Debian.
    install -d ${D}${datadir}/glib-2.0/schemas
    install_keybindings_schema org.gnome.shell.keybindings "${S}/data/org.gnome.shell.gschema.xml.in"
    install_keybindings_schema org.gnome.mutter.keybindings \
        "${UNPACKDIR}/mutter-49.1/data/org.gnome.mutter.gschema.xml.in"
}
