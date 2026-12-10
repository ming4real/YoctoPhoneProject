# ADR 001 · Layer boundary for temporary RAM boot

Accepted for the Addison prototype, 8 December 2026.

The phone's stock bootloader needs a board-specific kernel, device tree, and Android boot container. The shell can use Linux interfaces shared with other boards. This separation lets another machine use the same userspace and lets Addison update its kernel independently.

| Layer | Responsibility |
| --- | --- |
| `meta-yoctophone-bsp` | Selects the Addison kernel, carries its defconfig and DT patches, and owns any board firmware. Packages the deployed kernel, DTB, and ramdisk into the Motorola Android boot image and checks the bootloader-facing format and load addresses. |
| `meta-yoctophone-distro` | Selects and builds the RAM userspace image. Owns PID 1, the BusyBox shell, Linux configfs and CDC ACM setup, and boot-progress logging. The init locates any available USB device controller through sysfs. |
| kas | Composes the existing Wrynose layers and selects the machine, distro, and deployment target. |

The handoff is a deployed gzip-compressed cpio archive selected with `INITRAMFS_IMAGE`. The BSP's deployment recipe depends on that image and the kernel deployment. The distro can build `yoctophone-initramfs` for another compatible machine without referencing the Addison boot recipe or Qualcomm DT format. A board using this distro must supply kernel support for an external initramfs, configfs, and the USB gadget UDC and ACM function. Boot image packaging and the userspace image can be validated independently.

The downstream diagnostic target follows the same layer boundary. The BSP verifies and repackages the donor kernel and QCDT, including the board-specific storage restrictions. The distro owns the musl-linked static BusyBox, legacy Android USB gadget setup and pstore reader. Its `INITRAMFS_IMAGE` handoff uses LZMA-compressed cpio, which the donor kernel can unpack. The original Linux 6.18 target continues to use gzip and configfs. [Addison diagnostic target](addison-linux-bringup.md#downstream-diagnostic-boot-target)
