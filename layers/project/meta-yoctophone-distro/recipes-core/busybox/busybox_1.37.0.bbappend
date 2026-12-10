FILESEXTRAPATHS:prepend:yoctophone-addison-diagnostic := "${THISDIR}/files:"

SRC_URI:append:yoctophone-addison-diagnostic = " file://diagnostic-static.cfg"
BUSYBOX_SPLIT_SUID:yoctophone-addison-diagnostic = "0"
