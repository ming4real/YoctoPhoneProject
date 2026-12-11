require yoctophone-initramfs.bb

SUMMARY = "RAM-only USB shell and DRM/KMS test tools"
PACKAGE_INSTALL:append = " libdrm-tests"
