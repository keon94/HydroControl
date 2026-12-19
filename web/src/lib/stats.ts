// SPDX-License-Identifier: MIT
/**
 * The statistics pane's reckoning: which of the server's figures are on,
 * which show, and in what colour each group's box is drawn. The figures,
 * how each reads and what it needs read, are the server's
 * (engine/support/stats.py), shared with the tray icon; the page keeps only
 * its choices of them (Prefs.stats).
 */
import type { StatInfo } from "$client";
import { STAT_COLORS } from "./consts";
import type { StatColor, StatsPrefs } from "./models";

export const STATS_DEFAULT: StatsPrefs = { on: false, pos: "top", items: null, colors: {} };

/** The choices kept as `raw` (the old page's JSON); anything unreadable is the default. */
export function parseStats(raw: string | null): StatsPrefs {
  try {
    const saved: unknown = JSON.parse(raw ?? "null");
    if (typeof saved !== "object" || saved === null) return STATS_DEFAULT;
    const v = saved as Record<string, unknown>;
    return {
      on: !!v.on,
      pos: v.pos === "bottom" ? "bottom" : "top",
      items: Array.isArray(v.items) ? v.items.filter((i): i is string => typeof i === "string") : null,
      colors: knownColors(v.colors),
    };
  } catch {
    return STATS_DEFAULT;
  }
}

/** The group colours in `saved` that are still offered. */
function knownColors(saved: unknown): Record<string, string> {
  if (typeof saved !== "object" || saved === null) return {};
  return Object.fromEntries(Object.entries(saved).filter(
    (e): e is [string, string] => typeof e[1] === "string" && STAT_COLORS.some((c) => c.id === e[1])));
}

/** The ids of the figures turned on: every one offered until any was picked. */
export function statsOn(args: { prefs: StatsPrefs; offered: readonly StatInfo[] }): readonly string[] {
  return args.prefs.items ?? args.offered.map((s) => s.id);
}

/** The figures the pane shows, in the server's order: none while it's off. */
export function statsShown(args: { prefs: StatsPrefs; offered: readonly StatInfo[] }): StatInfo[] {
  if (!args.prefs.on) return [];
  const on = statsOn(args);
  return args.offered.filter((s) => on.includes(s.id));
}

/** The figures turned on once `id` is flipped. */
export function toggledStats(args: { prefs: StatsPrefs; offered: readonly StatInfo[]; id: string }): string[] {
  const on = statsOn(args);
  return on.includes(args.id) ? on.filter((x) => x !== args.id) : [...on, args.id];
}

/** The colours with `group`'s set to `color`; Plain is no colour of its own. */
export function tintedColors(args: { prefs: StatsPrefs; group: string; color: string }): Record<string, string> {
  const colors = Object.fromEntries(Object.entries(args.prefs.colors).filter(([g]) => g !== args.group));
  return args.color === "plain" ? colors : { ...colors, [args.group]: args.color };
}

/** The colour `group`'s box is drawn in, or null for the pane's own. */
export function tintOf(args: { prefs: StatsPrefs; group: string }): string | null {
  const id = args.prefs.colors[args.group];
  return STAT_COLORS.find((c: StatColor) => c.id === id)?.hex ?? null;
}

/** Each group with the figures of it that show, groups with none left out. */
export function groupStats(args: { groups: readonly string[]; shown: readonly StatInfo[] }):
  { group: string; stats: StatInfo[] }[] {
  return args.groups
    .map((group) => ({ group, stats: args.shown.filter((s) => s.group === group) }))
    .filter((g) => g.stats.length > 0);
}

/** What the daemon's stream is asked for: the shown figures' ids, or nothing. */
export function statsQuery(shown: readonly StatInfo[]): string | undefined {
  return shown.length ? shown.map((s) => s.id).join(",") : undefined;
}
