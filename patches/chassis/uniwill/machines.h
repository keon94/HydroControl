/* SPDX-License-Identifier: GPL-2.0-or-later */
/*
 * Machines the stock uniwill-laptop driver doesn't know, added without
 * copying the driver. hook.patch includes this file twice in
 * uniwill-acpi.c: once before uniwill_dmi_table, to define each machine's
 * feature descriptor, and once inside it, to add each machine's DMI entry.
 *
 * Each machine is one call, in its own file under patches/brands/:
 *
 *     UNIWILL_MACHINE(id, "Ident", MATCH(DMI_MATCH(...), ...),
 *                     UNIWILL_FEATURE_A | UNIWILL_FEATURE_B)
 *
 * The installer writes machines.list.h, which includes the detected
 * variant's file and nothing else. See docs/declarative-vendors.md,
 * "The kernel driver".
 */

#define MATCH(...) { __VA_ARGS__ }

#if defined(UNIWILL_EXTRA_DESCRIPTORS)
#define UNIWILL_MACHINE(id, name, dmi, feats) \
	static struct uniwill_device_descriptor id##_descriptor __initdata = { \
		.features = (feats), \
	};
#elif defined(UNIWILL_EXTRA_DMI)
#define UNIWILL_MACHINE(id, name, dmi, feats) \
	{ .ident = name, .matches = dmi, .driver_data = &id##_descriptor },
#else
#error "machines.h is included only by hook.patch's two include points"
#endif

#include "machines.list.h"

#undef UNIWILL_MACHINE
#undef MATCH
