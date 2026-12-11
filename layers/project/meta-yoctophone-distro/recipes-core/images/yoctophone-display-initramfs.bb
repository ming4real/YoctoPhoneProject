require yoctophone-initramfs.bb

SUMMARY = "RAM-only USB shell and DRM/KMS and input test tools"
PACKAGE_INSTALL:append = " libdrm-tests evtest"
