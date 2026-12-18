// SPDX-License-Identifier: MIT
/**
 * The Cooling card's choices: the fan and dock profiles a preset names for
 * the cooling shown, made on the Fans and Cooling dock pages. System first,
 * the name '' (none: the system's).
 */
import type { Choice } from "../lib/models";
import { AIR, coolName, coolView, selected, type PerfView } from "./perf";

/** System, picked as a profile: the preset names none. */
export const SYSTEM_CHOICE: Choice = { id: "", name: "System" };

/** Whether the card has the fans, the dock, or neither, in the cooling shown. */
export function coolingParts(v: PerfView): { fans: boolean; dock: boolean } {
  return { fans: !!v.fan?.supported, dock: coolView(v) !== AIR && !!v.dock?.supported };
}

/** The fan profiles of the cooling shown, the machine's own capitalised. */
export function fanChoices(v: PerfView): Choice[] {
  const f = v.fan;
  const c = coolView(v);
  const now = f?.cooling?.now ?? AIR;
  const list = f?.by_cooling?.[c] ?? (c === now ? f?.profiles : null) ?? [];
  const label = (p: { name: string; builtin: boolean }): string =>
    p.builtin ? p.name.charAt(0).toUpperCase() + p.name.slice(1) : p.name;
  return [SYSTEM_CHOICE, ...list.map((p) => ({ id: p.name, name: label(p) }))];
}

/** The user's dock profiles; the dock's own is System. */
export function dockChoices(v: PerfView): Choice[] {
  return [SYSTEM_CHOICE, ...(v.dock?.profiles ?? []).filter((p) => !p.builtin).map((p) => ({ id: p.name, name: p.name }))];
}

/** Whether the preset shown can't choose: Custom, or the machine's own. */
export function coolingFixed(v: PerfView): boolean {
  const p = selected(v);
  return !p || p.builtin;
}

/** Under the choices: what they are, or why there's none to make. */
export function coolingNote(v: PerfView): string {
  const p = selected(v);
  if (!p) return "Custom isn't a preset: pick one to choose its fan and dock profiles.";
  if (p.builtin) return `${p.name} is the machine's own: it leaves the fans and the dock to the system.`;
  return `The profiles this preset puts in force on ${coolName(v, coolView(v))}. They're made on the Fans and `
    + "Cooling Dock pages: Open shows the one chosen there, and saving it there while it's in force puts the change "
    + "in force at once.";
}
