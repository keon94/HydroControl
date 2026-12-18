// SPDX-License-Identifier: MIT
/** The preset in force, as the title bar and the window's title name it. */
import type { PresetListing } from "$client";

/**
 * The preset in force (Custom when none is), with the cooling when the
 * machine has more than one; null while there's nothing to say.
 */
export function describeRunning(presets: PresetListing | null): string | null {
  if (!presets?.presets.length) return null;
  const name = presets.presets.find((p) => p.id === presets.applied)?.name ?? "Custom";
  const { now, kinds } = presets.cooling;
  if (kinds.length < 2) return name;
  return `${name}, ${kinds.find((k) => k.id === now)?.name ?? now}`;
}
