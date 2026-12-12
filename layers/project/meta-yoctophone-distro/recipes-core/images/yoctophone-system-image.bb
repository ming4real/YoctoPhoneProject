SUMMARY = "Persistent Yoctophone system with a USB development console"
LICENSE = "MIT"

inherit core-image

YOCTOPHONE_UI ?= ""
IMAGE_INSTALL:append = " yoctophone-usb-acm util-linux-findmnt util-linux-lsblk ${YOCTOPHONE_UI}"
IMAGE_FEATURES += "empty-root-password allow-empty-password allow-root-login"
IMAGE_FSTYPES = "ext4"

ROOTFS_POSTPROCESS_COMMAND += "mask_development_image_resolver;"

mask_development_image_resolver() {
    # DNS is outside this image's scope. Resolver retries can delay sysinit
    # and keep the development console and graphical session from starting.
    install -d "${IMAGE_ROOTFS}${sysconfdir}/systemd/system"
    ln -snf /dev/null "${IMAGE_ROOTFS}${sysconfdir}/systemd/system/systemd-resolved.service"
}
