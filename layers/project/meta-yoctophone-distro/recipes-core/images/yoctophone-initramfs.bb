SUMMARY = "RAM-only diagnostic environment with a USB serial shell"
LICENSE = "MIT"

inherit core-image

PACKAGE_INSTALL = "busybox yoctophone-initramfs-init"
IMAGE_FEATURES = ""
IMAGE_LINGUAS = ""
IMAGE_FSTYPES = "cpio.gz"
IMAGE_NAME_SUFFIX = ""
IMAGE_ROOTFS_SIZE = "4096"
IMAGE_ROOTFS_EXTRA_SPACE = "0"
NO_RECOMMENDATIONS = "1"
