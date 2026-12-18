// SPDX-License-Identifier: MIT
/**
 * The Performance section's wording: the presets card (a column per mode),
 * and the bar at the foot, with why each of its actions can't be used and
 * what Apply now means.
 */
import type { PresetInfo } from "$client";
import { modeRefusal } from "../lib/modes";
import {
  choicesEdited, coolingNow, coolName, coolView, CUSTOM, hasDraft, isInForce, otherCooling, selected, selKey, shown,
  viewLabel, type PerfView,
} from "./perf";

/** The events that put a preset in force, by power source: what "Apply now" lasts until. */
export const PLUG_EVENTS: Readonly<Record<string, string>> = {
  ac: "plugging in the power brick",
  usbc: "plugging in USB-C",
  battery: "unplugging",
};

/** A preset's name, by id (the id itself if there's none). */
function presetName(v: PerfView, id: string | null | undefined): string {
  return v.listing.presets.find((p) => p.id === id)?.name ?? id ?? "";
}

/** What's running, beside the Presets title: the preset, or Custom and the mode it's based on. */
export function presetsStatus(v: PerfView): string {
  const act = v.listing.applied || CUSTOM;
  const base = v.listing.current.base;
  const baseName = v.listing.presets.find((p) => p.builtin && p.id === base)?.name ?? base;
  const name = act !== CUSTOM ? presetName(v, act) : baseName ? `Custom, based on ${baseName}` : "Custom";
  return v.listing.cooling.kinds.length > 1 ? `${name} · ${coolName(v, coolingNow(v))}` : name;
}

/** A preset in its mode's column. */
export interface PresetRow {
  readonly id: string;
  readonly name: string;
  /** Shown below. */
  readonly sel: boolean;
  /** In force. */
  readonly running: boolean;
  /** Its mode's active one: the performance button applies it. */
  readonly active: boolean;
  /** Its description, in the cooling shown. */
  readonly title: string;
  /** What its dot does. */
  readonly dotTitle: string;
}

/** A mode's column: its default and the presets made from it. `on`: the mode in force. */
export interface PresetColumn {
  readonly mode: PresetInfo;
  readonly on: boolean;
  readonly rows: readonly PresetRow[];
}

/** The presets, a column per mode, each the mode's default and then the user's made from it. */
export function presetColumns(v: PerfView): PresetColumn[] {
  const act = v.listing.applied || CUSTOM;
  const inForce = act === CUSTOM ? v.listing.current.base : v.listing.presets.find((p) => p.id === act)?.base;
  const key = selKey(v);
  const cv = coolView(v);
  return v.listing.presets.filter((m) => m.builtin).map((m) => ({
    mode: m,
    on: inForce === m.id,
    rows: v.listing.presets.filter((p) => p.base === m.id).map((p) => ({
      id: p.id, name: p.builtin ? "Default" : p.name, sel: p.id === key, running: p.id === act, active: p.active,
      title: (p.cooling[cv] ?? p).desc,
      dotTitle: p.active ? `${m.label || m.name}'s active preset: the performance button applies it`
        : `Make it ${m.label || m.name}'s active preset, without applying it`,
    })),
  }));
}

/** What the performance button does, or why it isn't in use. */
export function buttonNote(v: PerfView): string {
  const b = v.listing.button;
  return b.listening
    ? "The performance button beside the power key steps through the modes, applying each one's active preset."
    : `The performance button beside the power key isn't in use: ${b.error || "not listening"}.`;
}

/**
 * What Apply now means: in force now, until an event set to put a preset in
 * force happens (a power source with a preset set for it, the button).
 */
export function overriddenBy(v: PerfView): string {
  const onPower: Readonly<Record<string, string | null | undefined>> = v.listing.on_power;
  const events = Object.entries(PLUG_EVENTS).filter(([src]) => onPower[src])
    .map(([src, what]) => `${what} puts ${presetName(v, onPower[src])} in force`);
  if (v.listing.button.listening) events.push("the performance button steps to the next mode");
  const head = "Puts these settings in force now, in place of what's running.";
  return events.length ? `${head} They stay until something set to replace them happens: ${events.join("; ")}.`
    : `${head} Nothing is set to replace them: they stay until another preset is put in force.`;
}

/** The bar: what's shown, and why Undo, Save and Apply now can't be used ('' when they can). */
export interface PerfBarState {
  readonly name: string;
  readonly detail: string;
  readonly undo: string;
  readonly save: string;
  readonly apply: string;
}

/** Where the settings shown stand: unsaved, in force, or not (and why not, on another cooling). */
function standing(v: PerfView): string {
  const live = isInForce(v, shown(v));
  if (hasDraft(v)) return live ? "unsaved changes, in force" : "unsaved changes";
  if (live) return "in force";
  return otherCooling(v) ? `not in force: the machine is on ${coolName(v, coolingNow(v))}` : "not in force";
}

/** Why Apply now can't be used, or ''. */
function applyWhy(v: PerfView): string {
  const p = selected(v);
  const vs = shown(v);
  if (otherCooling(v)) {
    return `These are the settings for ${coolName(v, coolView(v))}; the machine is on ${coolName(v, coolingNow(v))}`;
  }
  const refused = modeRefusal({ native: v.listing.native, id: vs.base, source: v.source });
  if (refused) return refused;
  if (choicesEdited(v)) return "Save first: the fans and the dock follow a saved preset";
  const live = isInForce(v, vs);
  return live && (hasDraft(v) || !p || p.id === v.listing.applied) ? "Already in force" : "";
}

export function perfBar(v: PerfView): PerfBarState {
  const p = selected(v);
  const d = hasDraft(v);
  const nothing = "Nothing has changed";
  return {
    name: viewLabel(v, p),
    detail: standing(v),
    undo: d ? "" : nothing,
    save: !d ? nothing : !p ? "Custom isn't a preset: right-click a preset to add one"
      : p.builtin ? `${p.name} is the machine's own and can't change: right-click it to add a preset of your own` : "",
    apply: applyWhy(v),
  };
}
