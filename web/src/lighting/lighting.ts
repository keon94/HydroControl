// SPDX-License-Identifier: MIT
/**
 * The Lighting section's reckoning, apart from how it is drawn: the choices
 * each light offers, what the lightbar and the dock's light show before and
 * after an edit, which settings an effect takes, and how speed goes on the
 * wire.
 *
 * What the daemon serves comes from it: the keyboard's effects and the
 * settings each takes (/api/rgb/effects), the dock's light effects
 * (/api/dock). What it doesn't serve is here: the lightbar's modes and the
 * keyboard firmware's colour slots.
 */
import type { Dock, RgbStatus, Settings } from "$client";
import type { LightbarDraft, Choice, DockLightDraft, KeyboardDraft, KeyboardTab } from "../lib/models";

export const KEYBOARD_TABS: readonly (Choice & { readonly id: KeyboardTab })[] = [
  { id: "static", name: "Static" },
  { id: "effect", name: "Effect" },
  { id: "perkey", name: "Per-key" },
  { id: "off", name: "Off" },
];

/** The keyboard view a tab's id names; the effects' for an id that names none. */
export function keyboardTab(id: string): KeyboardTab {
  return KEYBOARD_TABS.find((t) => t.id === id)?.id ?? "effect";
}

/** A lightbar mode; `ownColors`: it runs on its own colours, whatever is picked. */
export interface LightbarMode extends Choice {
  readonly ownColors?: boolean;
}

/** The lightbar's modes (engine/lighting/rgb.py's lightbar refuses any other). */
export const LIGHTBAR_MODES: readonly LightbarMode[] = [
  { id: "static", name: "Static" },
  { id: "breathing", name: "Breathing" },
  { id: "off", name: "Off" },
  { id: "wave", name: "Wave", ownColors: true },
  { id: "clash", name: "Clash" },
  { id: "catchup", name: "Catchup", ownColors: true },
];

/**
 * Which lightbar modes animate. Speed is meaningless for a solid colour, and
 * offering a control that does nothing is a bug.
 */
const LIGHTBAR_ANIMATED: readonly string[] = ["breathing", "wave", "clash", "catchup"];

/**
 * The keyboard firmware's effect-colour slots, index for index as
 * ite8291r3-ctl defines them (`colors` in ite8291r3.py). Only the names are
 * authoritative; the swatch is an approximation.
 */
export const EFFECT_COLORS: readonly { readonly name: string; readonly swatch: string }[] = [
  { name: "none", swatch: "#2A2A2E" },
  { name: "red", swatch: "#FF3B30" },
  { name: "orange", swatch: "#FF9500" },
  { name: "yellow", swatch: "#FFE000" },
  { name: "green", swatch: "#4CD964" },
  { name: "blue", swatch: "#3E7BFA" },
  { name: "teal", swatch: "#37D6D6" },
  { name: "purple", swatch: "#9C6BFF" },
  { name: "random", swatch: "linear-gradient(135deg,#FF3B30,#FFE000,#4CD964,#37D6D6,#9C6BFF)" },
];

/** The keyboard's brightness scale (the library's) and the lightbar's. */
export const KEYBOARD_BRIGHTNESS_MAX = 50;
export const LIGHTBAR_BRIGHTNESS_MAX = 100;

/** Speed as the page shows it: higher is faster. */
export const SPEED = { min: 1, max: 10 } as const;

/** The keyboard's views before anything is picked. */
export const KEYBOARD_START: KeyboardDraft = {
  brightness: 34, save: true, correct: true, staticColor: "#37D6D6", effect: "rainbow", effectColor: 4, speed: 5,
};

/** The lightbar where the profile says nothing (rgb.py's LIGHTBAR_DEFAULTS). */
const LIGHTBAR_START: LightbarDraft = { mode: "static", color: "#8CBF73", brightness: 100, speed: 5 };

/** The dock light's colour where neither it nor the dock has one. */
const DOCK_COLOR = "#00B8FF";

/**
 * Speed on the wire runs BACKWARDS: 1 is fastest, 10 slowest. tuxedo-drivers
 * documents this for the lightbar ("Range slowest 0x0a to fastest 0x01").
 * The keyboard library only says 0-10 and never states a direction, so the
 * keyboard is taken to run the same way. Its own inverse: it also reads a
 * wire speed back onto the page's scale.
 */
export function wireSpeed(speed: number): number {
  return SPEED.min + SPEED.max - speed;
}

/** "rainbow" as "Rainbow". */
export function capitalised(s: string): string {
  return s.charAt(0).toUpperCase() + s.slice(1);
}

/** The keyboard's effects as buttons, in the daemon's order. */
export function effectChoices(params: Readonly<Record<string, readonly string[]>> | null): Choice[] {
  return Object.keys(params ?? {}).map((id) => ({ id, name: capitalised(id) }));
}

/** The effect shown: the one picked if the keyboard has it, else its first. */
export function shownEffect(args: { params: Readonly<Record<string, readonly string[]>> | null; picked: string }): string {
  const names = Object.keys(args.params ?? {});
  return !names.length || names.includes(args.picked) ? args.picked : (names[0] ?? args.picked);
}

/** Whether `effect` takes `setting` ("speed", "color"...), as the daemon says. */
export function effectTakes(params: Readonly<Record<string, readonly string[]>> | null, wanted: { effect: string; setting: string }): boolean {
  return (params?.[wanted.effect] ?? []).includes(wanted.setting);
}

/** An effect colour slot's name, as the line under the swatches says it. */
export function effectColorName(index: number): string {
  return capitalised(EFFECT_COLORS[index]?.name ?? "?");
}

/** The lightbar as the profile keeps it; its speed is the wire's, read back onto the page's scale. */
export function lightbarFromProfile(profile: Settings | null | undefined): LightbarDraft {
  const speed = profile?.lightbar_speed;
  return {
    mode: profile?.lightbar_mode ?? LIGHTBAR_START.mode,
    color: profile?.lightbar_color ?? LIGHTBAR_START.color,
    brightness: profile?.lightbar_brightness ?? LIGHTBAR_START.brightness,
    speed: speed === null || speed === undefined ? LIGHTBAR_START.speed : wireSpeed(speed),
  };
}

/** What the lightbar's mode makes of the colour and speed. */
export function lightbarTakes(mode: string): { readonly speed: boolean; readonly color: boolean } {
  return { speed: LIGHTBAR_ANIMATED.includes(mode), color: !LIGHTBAR_MODES.find((m) => m.id === mode)?.ownColors };
}

/** Whether the dock's light card is shown: while the dock's service runs and its light has effects. */
export function dockLightOffered(dock: Dock | null): boolean {
  return !!dock?.running && !!dock.light_effects?.length;
}

/** The dock's light as shown: the edit, else as kept, its colour the kept one, the dock's, or a default. */
export function dockLightShown(dock: Dock, draft: DockLightDraft | null): DockLightDraft {
  if (draft) return draft;
  return { effect: dock.light?.effect ?? "system", color: dock.light?.color ?? dock.light_default?.color ?? DOCK_COLOR };
}

/** The dock light's choices: the system's, its effects, off. */
export function dockLightChoices(dock: Dock): Choice[] {
  return [
    { id: "system", name: "System" },
    ...(dock.light_effects ?? []).map((e) => ({ id: e.name, name: e.label })),
    { id: "off", name: "Off" },
  ];
}

/** What the dock light's effect does with a colour: none sent, none at all, its own, or the one picked. */
export function dockLightColor(dock: Dock, effect: string): "system" | "off" | "own" | "pick" {
  if (effect === "system" || effect === "off") return effect;
  return dock.light_effects?.find((e) => e.name === effect)?.own_colors ? "own" : "pick";
}

/** The line a per-key write ends with: how many keys, in what, and whether the keyboard kept it. */
export function appliedText(args: { keys: number; saved?: boolean | null; color?: string }): string {
  const what = args.color ? `applied ${args.color} to ${String(args.keys)} keys` : `applied ${String(args.keys)} keys`;
  return `${what}${args.saved ? " · saved to flash" : ""}`;
}

/** What a light's tag says: what drives it, or that it isn't there. Null until known, or with nothing to say. */
export function lightTag(status: RgbStatus | null, light: "keyboard" | "lightbar"): string | null {
  if (!status) return null;
  const there = status[light];
  const said = status[light === "keyboard" ? "keyboard_error" : "lightbar_error"];
  if (!there) return "not found";
  return said || null;
}

/** Why a light isn't there, as the daemon says it; null while it is, or isn't known. */
export function lightMissing(status: RgbStatus | null, light: "keyboard" | "lightbar"): string | null {
  if (!status || status[light]) return null;
  return status[light === "keyboard" ? "keyboard_error" : "lightbar_error"] || null;
}
