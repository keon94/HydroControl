/* SPDX-License-Identifier: GPL-2.0-or-later */
/*
 * Eluktronics HYDROC-16 G1 (Intel, EC project ID 0x19).
 *
 * The features this project's G1 ran with, all measured on one (EC 1.17):
 * charge limit and modes, the touchpad and Super keys, both fans and
 * temperatures, AC auto-boot, USB power share, and the cTGP offset, which
 * HydroControl sets through ctgp_offset. No lightbar: the EC's lightbar
 * registers drive nothing on this model (the ITE 8233 is reached over USB).
 *
 * Not run on a G1 since: this project has none left (config/ marks the
 * variant untested). The product SKU is the G1's, as config/ matches it.
 */
UNIWILL_MACHINE(hydroc16g1, "Eluktronics HYDROC-16 G1",
	MATCH(DMI_MATCH(DMI_SYS_VENDOR, "ELUKTRONICS"),
	      DMI_EXACT_MATCH(DMI_PRODUCT_SKU, "HYDROC-16 G1")),
	UNIWILL_FEATURE_FN_LOCK |
	UNIWILL_FEATURE_SUPER_KEY |
	UNIWILL_FEATURE_TOUCHPAD_TOGGLE |
	UNIWILL_FEATURE_BATTERY_CHARGE_LIMIT |
	UNIWILL_FEATURE_BATTERY_CHARGE_MODES |
	UNIWILL_FEATURE_CPU_TEMP |
	UNIWILL_FEATURE_GPU_TEMP |
	UNIWILL_FEATURE_PRIMARY_FAN |
	UNIWILL_FEATURE_SECONDARY_FAN |
	UNIWILL_FEATURE_NVIDIA_CTGP_CONTROL |
	UNIWILL_FEATURE_AC_AUTO_BOOT |
	UNIWILL_FEATURE_USB_POWERSHARE)
