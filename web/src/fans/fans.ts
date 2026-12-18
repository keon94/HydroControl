// SPDX-License-Identifier: MIT
/**
 * The Fans section's arithmetic and wording: plain functions of what the
 * daemon said and what's picked here (`FanView`), so each can be read and
 * tested on its own.
 *
 * The fans follow the preset in force, which names a fan profile for each
 * cooling (air, the dock's), or leaves the fans to the system. Each cooling
 * has its own profiles; the page shows one cooling's, the one in force
 * unless another is picked, and only makes and changes them: saving the one
 * in force writes it to the fans at once.
 *
 * A machine's point is {up_c, down_c, duty}: the duty from `up_c` rising,
 * held until the temperature falls back below `down_c`. The hysteresis is
 * up − down, the same for every point of a curve; at least 1 °C (none is a
 * fan that hunts). A first point below 30 °C is the firmware's off band.
 */
import type { FanPoint, FanProfile, Fans, PresetInfo, PresetListing, Telemetry } from "$client";
import { CURVE_T_MAX, CURVE_T_MIN, PWM_MAX } from "../lib/consts";
import { between, clamp, pushRanks } from "../lib/edit/curve";
import { readFigure, type CurveSpec } from "../lib/models";

/** System, the fans left to the firmware, picked like a profile: it has no name. */
export const FAN_SYSTEM = "";
/** The least duty a profile's points may have, where the machine doesn't say. */
const MIN_DUTY_DEFAULT = 25;
/** The hysteresis a curve with no rising point is said to have. */
const HYST_DEFAULT = 3;

/** A fan's card: its chart, and the readings that go with it. */
export interface FanCard {
  readonly id: string;
  readonly name: string;
  readonly temp: string;
  readonly pwm: string;
  readonly rpm: string;
}

export const FAN_CARDS: readonly FanCard[] = [
  { id: "cpu", name: "CPU fan", temp: "cpu_temp_c", pwm: "pwm1", rpm: "fan1_rpm" },
  { id: "gpu", name: "GPU fan", temp: "gpu_temp_c", pwm: "pwm2", rpm: "fan2_rpm" },
];

/** Changes to a profile's curves, not saved yet: of `name`, in `cooling`. */
export interface FanDraft {
  name: string;
  cooling: string;
  curves: Record<string, FanPoint[]>;
}

/** What the page works from: the daemon's fans and presets, and what's picked here. */
export interface FanView {
  readonly fan: Fans;
  readonly presets: PresetListing | null;
  /** The profile picked, FAN_SYSTEM for System; null: the one in force. */
  readonly picked: string | null;
  /** The cooling picked; null: the one in force. */
  readonly cool: string | null;
  readonly draft: FanDraft | null;
}

/** The curves shown: System's (none), a profile's, or its draft. */
export interface FanShown {
  readonly name: string;
  readonly system: boolean;
  readonly builtin: boolean;
  readonly draft: boolean;
  readonly curves: Readonly<Record<string, readonly FanPoint[]>>;
}

/** The cooling in force. */
export function coolingNow(fan: Fans): string {
  return fan.cooling?.now ?? "air";
}

/** A cooling's name, by id. */
export function coolingName(fan: Fans, id: string): string {
  return fan.cooling?.kinds.find((c) => c.id === id)?.name ?? id;
}

/** The cooling shown: the one picked, if the machine has it, else the one in force. */
export function coolingShown(v: FanView): string {
  return v.cool && v.fan.cooling?.kinds.some((c) => c.id === v.cool) ? v.cool : coolingNow(v.fan);
}

/** Whether the cooling shown isn't the one in force. */
export function otherCooling(v: FanView): boolean {
  return coolingShown(v) !== coolingNow(v.fan);
}

/** The profiles of cooling `c` (System isn't one of them). */
export function profilesOf(fan: Fans, c: string): readonly FanProfile[] {
  return fan.by_cooling?.[c] ?? (c === coolingNow(fan) ? fan.profiles : null) ?? [];
}

/** Profile `name` of the cooling shown, or null. */
export function findProfile(v: FanView, name: string): FanProfile | null {
  return profilesOf(v.fan, coolingShown(v)).find((p) => p.name === name) ?? null;
}

/** A profile as it's named: the machine's own capitalised. */
export function profileLabel(p: { name: string; builtin: boolean; system?: boolean }): string {
  if (p.system) return "System";
  return p.builtin ? p.name.charAt(0).toUpperCase() + p.name.slice(1) : p.name;
}

/** Profile `name` as it's named in cooling `c`; no name is System. */
export function nameIn(v: FanView, at: { name: string | null; c: string }): string {
  const p = at.name ? profilesOf(v.fan, at.c).find((x) => x.name === at.name) : null;
  return p ? profileLabel(p) : at.name || "System";
}

/** The preset in force, or null for Custom. */
export function presetInForce(presets: PresetListing | null): PresetInfo | null {
  return presets?.presets.find((p) => p.id === presets.applied) ?? null;
}

/** The fan profile preset `p` names for cooling `c`. */
function presetFanProfile(p: PresetInfo, c: string): string | null {
  return (p.cooling[c] ?? p).fan_profile ?? null;
}

/**
 * Whether the fans are the system's in cooling `c`: in the cooling in force,
 * as they are; in another, as the preset in force leaves them there.
 */
export function systemIn(v: FanView, c: string): boolean {
  if (c === coolingNow(v.fan)) return v.fan.system;
  const p = presetInForce(v.presets);
  return !!p && !presetFanProfile(p, c);
}

/**
 * The fan profile in force in cooling `c`, by name, or null for the
 * system's: in the cooling in force, the one the fans are on; in another,
 * the one the preset in force puts there when the machine goes into it.
 */
export function inForce(v: FanView, c: string): string | null {
  if (c === coolingNow(v.fan)) return v.fan.system ? null : v.fan.active_profile ?? null;
  const p = presetInForce(v.presets);
  return p ? presetFanProfile(p, c) : null;
}

/** The profile shown: the one picked, else the one in force, System included; null for curves of no profile. */
export function selected(v: FanView): string | null {
  const view = coolingShown(v);
  if (v.picked === FAN_SYSTEM) return FAN_SYSTEM;
  if (v.picked && findProfile(v, v.picked)) return v.picked;
  return inForce(v, view) ?? (systemIn(v, view) ? FAN_SYSTEM : null);
}

/**
 * The curves shown: the draft of the one picked until Undo or Save, else its
 * curves; System's have none, as the firmware's can't be read.
 */
export function shown(v: FanView): FanShown | null {
  const sel = selected(v);
  if (sel === FAN_SYSTEM) return { name: FAN_SYSTEM, system: true, builtin: false, draft: false, curves: {} };
  const d = v.draft;
  if (d && d.name === sel && d.cooling === coolingShown(v)) {
    return { name: d.name, system: false, builtin: false, draft: true, curves: d.curves };
  }
  const p = sel === null ? null : findProfile(v, sel);
  return p ? { name: p.name, system: false, builtin: p.builtin, draft: false, curves: p.curves } : null;
}

/** A new draft of what's shown, in the cooling shown: its curves, copied. */
export function draftOf(v: FanView, s: FanShown): FanDraft {
  const curves: Record<string, FanPoint[]> = {};
  for (const [k, pts] of Object.entries(s.curves)) curves[k] = pts.map((p) => ({ ...p }));
  return { name: s.name, cooling: coolingShown(v), curves };
}

/** The curves a profile added from `from` starts with: its draft's, if it has one here, else its saved ones. */
export function curvesToAdd(v: FanView, from: string): Record<string, FanPoint[]> {
  const d = v.draft;
  if (d && d.name === from && d.cooling === coolingShown(v)) return d.curves;
  return { ...(findProfile(v, from)?.curves ?? {}) };
}

/** Whether profile `name` is the one in force in the cooling shown. */
export function isLive(v: FanView, name: string | null): boolean {
  return !!name && inForce(v, coolingShown(v)) === name;
}

/** What the fan curves are waiting on, in words, or '' when nothing. */
export function busyText(fan: Fans): string {
  if (fan.busy === "writing") return "writing to the fans…";
  return fan.busy === "reading" ? "reading the curves…" : "";
}

/** Whether the ring on System's charts is the firmware's: the fans are the system's now, in the cooling shown. */
export function systemLive(v: FanView): boolean {
  return v.fan.system && !busyText(v.fan) && !otherCooling(v);
}

/** The least duty a point may have. */
export function minDuty(fan: Fans): number {
  return fan.min_duty || MIN_DUTY_DEFAULT;
}

/** A curve's hysteresis: the most common up − down of its rising points (the smallest of a tie). */
export function hysteresisOf(points: readonly FanPoint[]): number {
  const counts = new Map<number, number>();
  for (const p of points) if (p.up_c > 0) counts.set(p.up_c - p.down_c, (counts.get(p.up_c - p.down_c) ?? 0) + 1);
  const ranked = [...counts].sort((a, b) => b[1] - a[1] || a[0] - b[0]);
  return ranked[0]?.[0] ?? HYST_DEFAULT;
}

/**
 * Point `i` moved to (`t`, `y`): across between its neighbours, its `down_c`
 * keeping the same distance below (a point in the off band keeps its
 * temperature); up to a whole duty no lower than the floor, pushing the
 * others out of its way. Monotonic by construction, so a curve the daemon
 * would refuse can't be made here.
 */
export function moveFanPoint(args: {
  points: readonly FanPoint[]; i: number; at: { t: number; y: number }; fan: Fans;
}): FanPoint[] {
  const { points, i } = args;
  const p = points[i];
  if (!p) return [...points];
  const duty = clamp(Math.round(args.at.y), { lo: minDuty(args.fan), hi: 100 });
  const duties = pushRanks({ ranks: points.map((q) => q.duty), i, v: duty });
  const moved = points.map((q, j) => ({ ...q, duty: duties[j] ?? q.duty }));
  if (p.up_c < CURVE_T_MIN) return moved;
  const hi = Math.min(CURVE_T_MAX, args.fan.max_temp_c || CURVE_T_MAX);
  const up = between({ temps: points.map((q) => q.up_c), i, t: args.at.t, lo: CURVE_T_MIN, hi });
  moved[i] = { up_c: up, down_c: Math.max(0, up - (p.up_c - p.down_c)), duty };
  return moved;
}

/** Every rising point's `down_c` `n` °C below its `up_c`. */
export function withHysteresis(points: readonly FanPoint[], n: number): FanPoint[] {
  return points.map((p) => (p.up_c > 0 ? { ...p, down_c: Math.max(0, p.up_c - n) } : { ...p }));
}

/** The duty a PWM reading stands for, to the half percent. */
export function dutyOf(pwm: number): number {
  return Math.round((pwm * 200) / PWM_MAX) / 2;
}

/**
 * A fan's chart. System's and the machine's own are read-only; the least
 * duty is a profile's, not the firmware's. The ring is where the machine is:
 * on System's charts the firmware's, else only in the cooling in force.
 */
export function fanSpec(args: { v: FanView; card: FanCard; tel: Telemetry }): CurveSpec {
  const { v, card } = args;
  const s = shown(v);
  const pts = s?.curves[card.id] ?? [];
  const sys = !!s?.system;
  const t = readFigure(args.tel, card.temp);
  const pwm = readFigure(args.tel, card.pwm);
  const hidden = sys ? !systemLive(v) : otherCooling(v);
  return {
    points: pts.map((p) => ({
      t: p.up_c, y: p.duty, fixed: p.up_c < CURVE_T_MIN,
      tip: `${String(p.up_c)}°C → ${String(p.duty)}%  (falls back below ${String(p.down_c)}°C)`,
    })),
    path: "line",
    floor: sys ? 0 : minDuty(v.fan),
    readonly: sys || !!s?.builtin,
    live: pwm === null || t === null || hidden ? null : { t, y: dutyOf(pwm) },
  };
}

/** Where profile `name` stands in the cooling shown: in force, the preset's there, or not. */
function whereText(v: FanView, live: boolean): string {
  if (!live) return "not in force";
  return otherCooling(v) ? `the preset's for ${coolingName(v.fan, coolingShown(v))}` : "in force";
}

/** The action bar's status, and why Undo and Save can't be used ('' when they can). */
export function barState(v: FanView): { name: string; detail: string; undo: string; save: string } {
  const view = coolingName(v.fan, coolingShown(v));
  const nothing = "Nothing has changed";
  if (selected(v) === FAN_SYSTEM) {
    return {
      name: "System", detail: `${view} · ${whereText(v, systemIn(v, coolingShown(v)))}`,
      undo: nothing, save: "System leaves the fans to the firmware: there's nothing of it to change",
    };
  }
  const s = shown(v);
  if (!s) return { name: "No profile", detail: view, undo: nothing, save: nothing };
  const live = isLive(v, s.name);
  const busy = busyText(v.fan);
  const state = [s.draft ? "unsaved changes" : "", whereText(v, live)].filter(Boolean).join(", ");
  const label = profileLabel(s);
  return {
    name: label, detail: `${view} · ${state}${busy && live && !otherCooling(v) ? ` · ${busy}` : ""}`,
    undo: s.draft ? "" : nothing,
    save: !s.draft ? nothing
      : s.builtin ? `${label} is the machine's own and can't change: right-click it to add a profile of your own` : "",
  };
}

/** What the Fan control card says is in force: the profile, System, or curves of no profile. */
export function controlText(v: FanView): string {
  const now = coolingNow(v.fan);
  const name = inForce(v, now);
  const busy = busyText(v.fan);
  const label = name ? nameIn(v, { name, c: now }) : v.fan.system ? "System" : busy ? "…" : "Curves of no profile";
  const many = (v.fan.cooling?.kinds.length ?? 0) > 1;
  return `${label}${many ? ` · ${coolingName(v.fan, now)}` : ""}${busy ? ` · ${busy}` : ""}`;
}

/** The profile in force, when it isn't the one shown: the way back to it. */
export function backTo(v: FanView): string | null {
  const now = coolingNow(v.fan);
  const name = inForce(v, now);
  return name && !(coolingShown(v) === now && selected(v) === name) ? name : null;
}

/** The pills to pick from: System first, then the cooling shown's profiles, the one in force marked. */
export function profileChoices(v: FanView): { id: string; name: string; builtin: boolean }[] {
  const view = coolingShown(v);
  const mark = otherCooling(v) ? " · the preset's" : " · in force";
  const live = inForce(v, view);
  return [
    { id: FAN_SYSTEM, name: `System${systemIn(v, view) ? mark : ""}`, builtin: true },
    ...profilesOf(v.fan, view).map((p) => ({
      id: p.name, name: `${profileLabel(p)}${p.name === live ? mark : ""}`, builtin: p.builtin,
    })),
  ];
}

/** The coolings to show the profiles of, the one in force marked. */
export function coolingChoices(fan: Fans): { id: string; name: string }[] {
  const now = coolingNow(fan);
  return (fan.cooling?.kinds ?? []).map((c) => ({ id: c.id, name: `${c.name}${c.id === now ? " · in force" : ""}` }));
}

/** Under System's charts: why there's no curve, and what the ring is. */
export function systemNote(v: FanView): string {
  return `System leaves the fans to the firmware, which doesn't say what curve it follows${
    systemLive(v) ? "" : ": a ring shows where it has them while it does"}. Pick a profile for curves to change.`;
}
