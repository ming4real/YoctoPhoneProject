FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

# Match the wlroots patch queue used by Phoc 0.54 when it embeds wlroots.
SRC_URI:append = " file://0001-Revert-layer-shell-error-on-0-dimension-without-anch.patch"
