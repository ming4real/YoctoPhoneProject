require yoctophone-initramfs.bb

SUMMARY = "RAM-only diagnostic environment for the downstream Android kernel"
COMPATIBLE_MACHINE = "^addison$"
PACKAGE_INSTALL = "busybox yoctophone-legacy-ram-init"
IMAGE_FSTYPES = "cpio.lzma"
KERNEL_DEPLOY_DEPEND = ""
