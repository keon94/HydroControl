/* SPDX-License-Identifier: GPL-2.0-or-later */
/*
 * Eluktronics HYDROC-16 G2 (AMD, EC project ID 0x1A).
 *
 * The board TUXEDO ships as the Stellaris 16 Gen7 AMD (X6FR5xxY), so this
 * starts from that board's features and departs only on evidence:
 *
 *  - BATTERY_CHARGE_MODES and AC_AUTO_BOOT are added. The vendor's Windows
 *    tool, on a G2, drives 0x07A6 bits 5:4 with the values this driver
 *    writes (100/80/60 %), and 0x0726 bit 3.
 *  - NVIDIA_CTGP_CONTROL is left out. Claiming it writes the cTGP, TPP and
 *    Dynamic Boost offsets (0x0743..0x0746) on every load, and what the
 *    G2's firmware keeps there for its RTX 5090 has not been read.
 *  - BATTERY_CHARGE_LIMIT, TOUCHPAD_TOGGLE and USB_POWERSHARE are left
 *    out: the threshold register isn't effective on this EC family, and
 *    the other two are unmeasured on a G2.
 *
 * board_name is a bare "HYDROC-16" on the G2, so the product name decides.
 */
UNIWILL_MACHINE(hydroc16g2, "Eluktronics HYDROC-16 G2",
	MATCH(DMI_MATCH(DMI_SYS_VENDOR, "Eluktronics"),
	      DMI_EXACT_MATCH(DMI_PRODUCT_NAME, "HYDROC-16 G2")),
	UNIWILL_FEATURE_FN_LOCK |
	UNIWILL_FEATURE_SUPER_KEY |
	UNIWILL_FEATURE_BATTERY_CHARGE_MODES |
	UNIWILL_FEATURE_CPU_TEMP |
	UNIWILL_FEATURE_GPU_TEMP |
	UNIWILL_FEATURE_PRIMARY_FAN |
	UNIWILL_FEATURE_SECONDARY_FAN |
	UNIWILL_FEATURE_AC_AUTO_BOOT)
