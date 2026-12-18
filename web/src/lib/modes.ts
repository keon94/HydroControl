// SPDX-License-Identifier: MIT
/**
 * The machine's own modes, as more than one section reads them: which the
 * firmware refuses on a power source, and why.
 */
import type { NativeMode } from "$client";
import { POWER_SOURCES } from "./consts";

/** Why the firmware won't take mode `id` on power `source`, or "" if it will (or the source isn't known). */
export function modeRefusal(args: { native: readonly NativeMode[]; id: string | null; source: string | null }): string {
  const m = args.native.find((n) => n.id === args.id);
  if (!args.source || !m?.refused_on.includes(args.source)) return "";
  const where = args.source === "battery" ? "battery" : POWER_SOURCES[args.source] ?? args.source;
  return `${m.label} can't be used on ${where}: the firmware keeps the mode it's in`;
}
