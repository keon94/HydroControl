// SPDX-License-Identifier: MIT
/**
 * The Cooling dock section's choices and wording: plain functions of what
 * the daemon said (the dock's status and its profiles) and what's picked
 * here (`DockView`), so each can be read and tested on its own.
 *
 * A dock profile names a fan curve and a pump curve, each following the
 * hotter of the CPU and GPU, which the server follows; or the system's
 * (nothing sent: the dock runs at what the connect sequence set, or at what
 * other software tells it). System, the dock's own, leaves both to the
 * system. The preset in force names the profile in force; this page makes
 * and changes them, one at a time: the one picked, else the one in force.
 * A change is a draft until Undo or Save; saving the one in force sends it.
 */
import type { Dock, DockProfile, DockProfiles, PresetListing, PumpCurve, Telemetry } from "$client";
import { DOCK_FILL_S_DEFAULT } from "../lib/consts";
import type { CurveSpec, DockDraft, ProfileChoice } from "../lib/models";
import {
  capitalise, curveSpec, hotOf, pumpBlock, pumpCautions, pumpName, type CurveBounds, type Device, type DockCurves,
} from "./curves";

/** The dock's own profile, the one in force when none is named. */
export const DOCK_SYSTEM = "System";

/** What the page works from: the daemon's dock profiles and status, and what's picked here. */
export interface DockView {
  readonly profiles: DockProfiles;
  /** The dock's link as last heard; null before it's read. */
  readonly status: Dock | null;
  /** The profile picked; null: the one in force. */
  readonly picked: string | null;
  readonly draft: DockDraft | null;
}

/** The profile shown: a profile's curves, or its draft's. */
export interface DockShown extends DockDraft {
  readonly builtin: boolean;
  readonly draft: boolean;
}

/** The profile in force, by name. */
export function inForce(v: DockView): string {
  return v.profiles.in_force ?? DOCK_SYSTEM;
}

/** Profile `name`, or null. */
export function findProfile(v: DockView, name: string): DockProfile | null {
  return v.profiles.profiles.find((p) => p.name === name) ?? null;
}

/** The profile shown: the one picked, if there is one by that name, else the one in force. */
export function selected(v: DockView): string {
  return v.picked && findProfile(v, v.picked) ? v.picked : inForce(v);
}

/** Whether the profile shown is the one in force. */
export function isLive(v: DockView): boolean {
  return selected(v) === inForce(v);
}

/** The curves shown: the draft of the one picked until Undo or Save, else its own; System's are the system's. */
export function shown(v: DockView): DockShown {
  const sel = selected(v);
  const d = v.draft;
  const p = findProfile(v, sel);
  if (d && d.name === sel) return { name: d.name, fan: d.fan, pump: d.pump, builtin: !!p?.builtin, draft: true };
  if (!p) return { name: DOCK_SYSTEM, fan: null, pump: null, builtin: true, draft: false };
  return { name: p.name, fan: p.fan ?? null, pump: p.pump ?? null, builtin: p.builtin, draft: false };
}

/** A new draft of what's shown: its curves, copied. */
export function draftOf(s: DockShown): DockDraft {
  return { name: s.name, fan: structuredClone(s.fan), pump: structuredClone(s.pump) };
}

/** The curves a profile added from `from` starts with: its draft's, if it has one, else its saved ones. */
export function curvesToAdd(v: DockView, from: string): DockCurves {
  const d = v.draft;
  const src = d && d.name === from ? d : findProfile(v, from);
  return { fan: src?.fan ?? null, pump: src?.pump ?? null };
}

/** The curves a device starts from when it's taken off the system: the daemon's defaults; null without them. */
export function startCurves(status: Dock | null): DockCurves | null {
  const d = status?.defaults;
  return d ? { fan: structuredClone(d.fan_curve), pump: structuredClone(d.pump_curve) } : null;
}

/** The pump's steps, lowest first. */
export function pumpModes(v: DockView): readonly string[] {
  return v.status?.pump_modes ?? v.profiles.pump_modes ?? [];
}

/** The step that stops the pump, if the dock has one. */
export function pumpOff(v: DockView): string | null {
  return v.status?.pump_off ?? v.profiles.pump_off ?? null;
}

/** What a curve is edited within; null without the daemon's limits, when nothing is edited. */
export function boundsOf(v: DockView): CurveBounds | null {
  const status = v.status;
  if (!status?.limits) return null;
  const range = status.fan_range ?? v.profiles.fan_range ?? { min: 0, max: 100 };
  const limits = status.limits;
  return { limits, range, modes: pumpModes(v) };
}

/** The pills to pick from: every profile, System first as the daemon lists them, the one in force marked. */
export function profileChoices(v: DockView): ProfileChoice[] {
  const live = inForce(v);
  return v.profiles.profiles.map((p) => ({
    id: p.name, name: `${p.name}${p.name === live ? " · in force" : ""}`, builtin: p.builtin,
  }));
}

/** The preset in force, by name, or null for Custom. */
export function presetName(presets: PresetListing | null): string | null {
  return presets?.presets.find((p) => p.id === presets.applied)?.name ?? null;
}

/**
 * The action bar's status, and why Undo and Save can't be used ('' when
 * they can). `block`: why the pump curve can't be saved, or ''.
 */
export function barState(v: DockView, block: string): { name: string; detail: string; undo: string; save: string } {
  const s = shown(v);
  const nothing = "Nothing has changed";
  const detail = [s.draft ? "unsaved changes" : "", isLive(v) ? "in force" : "not in force"].filter(Boolean).join(", ");
  const save = !s.draft ? nothing
    : s.builtin ? `${s.name} is the dock's own and can't change: right-click it to add a profile of your own`
      : block ? "The pump curve stops the pump where it may not" : "";
  return { name: s.name, detail, undo: s.draft ? "" : nothing, save };
}

/** What device `dev` was last sent, in words. */
export function sentText(status: Dock | null, dev: Device): string {
  if (dev === "fan") return status?.fan === null || status?.fan === undefined ? "—" : `${String(status.fan)} %`;
  return status?.pump ? pumpName(status, status.pump) : "—";
}

/** What device `dev` runs at with no curve of ours, in words; null where the daemon doesn't say. */
export function defaultText(status: Dock | null, dev: Device): string | null {
  const d = status?.defaults;
  if (!d) return null;
  return dev === "fan" ? `${String(d.fan)} %` : pumpName(status, d.pump);
}

/** A temperature, rounded, or a dash. */
export function tempText(t: number | null): string {
  return t === null ? "—" : `${String(Math.round(t))} °C`;
}

/** The dock's flow meter, as it last reported; null before its first report, or while it fills. */
export function flowTag(status: Dock): { text: string; warn: boolean } | null {
  if (!status.present || status.priming || status.flow === null || status.flow === undefined) return null;
  if (status.flow) return { text: "coolant flowing", warn: false };
  return { text: pumpStopped(status) ? "no flow (pump off)" : "no coolant flow", warn: true };
}

/** Whether the dock was last told to stop the pump. */
function pumpStopped(status: Dock): boolean {
  return !!status.pump_off && status.pump === status.pump_off;
}

/** How long the dock has been connected, after its address; '' when not known. */
export function uptimeText(status: Dock): string {
  return status.uptime ? ` · up ${String(Math.round(status.uptime))}s` : "";
}

/** The fill routine: how long it runs, how far along it is, and whether the dock reports no flow. */
export function fillState(status: Dock): { total: number; progress: string | null; dry: boolean } {
  const p = status.priming;
  const total = Math.round(p?.total_s ?? DOCK_FILL_S_DEFAULT);
  return {
    total,
    progress: p ? `${String(Math.round(p.elapsed_s))} / ${String(total)} s` : null,
    dry: status.flow === false && !pumpStopped(status),
  };
}

/** A device's card, as shown: whether it's on a curve, what was sent, its chart and what's said under it. */
export interface CurveCardView {
  readonly dev: Device;
  readonly title: string;
  /** On a curve of ours, else the system's (nothing sent). */
  readonly custom: boolean;
  /** Whether it can be put on a curve: the daemon says what curve to start from. */
  readonly canCustom: boolean;
  readonly builtin: boolean;
  readonly name: string;
  /** What was last sent, while the profile shown is in force; else null. */
  readonly sent: string | null;
  readonly hot: string;
  readonly dflt: string | null;
  readonly spec: CurveSpec;
  readonly hysteresis: number;
  readonly hystMax: number;
  /** The pump's: what its stop step is for; null without one. */
  readonly offNote: string | null;
  /** The pump's: why it can't be saved, or ''. */
  readonly block: string;
  readonly cautions: readonly string[];
  readonly voltsUnknown: boolean;
}

/** What the pump's card says beyond its chart: its stop step, why it can't be saved, its cautions. */
function pumpNotes(v: DockView, curve: PumpCurve | null): Pick<CurveCardView, "offNote" | "block" | "cautions" | "voltsUnknown"> {
  const status = v.status;
  const limits = status?.limits ?? null;
  const off = pumpOff(v);
  return {
    offNote: off && limits ? `${capitalise(off)} stops the pump: only at the cool end, and the curve must start it `
      + `again by ${String(limits.pump_off_max_c)} °C. If the temperature can't be read, or the service stops, it's started again.`
      : null,
    block: pumpBlock({ curve, off, limits }),
    cautions: pumpCautions(curve, status?.pump_caution),
    voltsUnknown: !Object.keys(status?.pump_volts ?? {}).length,
  };
}

/** The fan's card says nothing beyond its chart. */
const FAN_NOTES = { offNote: null, block: "", cautions: [], voltsUnknown: false } as const;

/** Device `dev`'s card for the profile shown. */
export function curveCard(args: { v: DockView; dev: Device; tel: Telemetry }): CurveCardView {
  const { v, dev, tel } = args;
  const s = shown(v);
  const { status } = v;
  const limits = status?.limits;
  const curve = s[dev];
  const live = isLive(v);
  const hysteresis = curve?.hysteresis_c ?? 0;
  return {
    dev, title: dev === "pump" ? "Pump" : "Fan", custom: curve !== null, canCustom: !!status?.defaults,
    builtin: s.builtin, name: s.name, sent: live ? sentText(status, dev) : null,
    hot: tempText(hotOf(tel)), dflt: defaultText(status, dev),
    spec: curveSpec({ curves: s, dev, status, tel, modes: pumpModes(v), readonly: s.builtin || !limits, live }),
    hysteresis, hystMax: limits?.hysteresis_max_c ?? hysteresis,
    ...(dev === "pump" ? pumpNotes(v, s.pump) : FAN_NOTES),
  };
}
