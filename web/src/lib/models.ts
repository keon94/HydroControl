// SPDX-License-Identifier: MIT
/**
 * The page's own records: what it shows and how, as opposed to what the
 * daemon says (those shapes are the generated client's, `$client`).
 * The TypeScript counterpart of a Python `models.py`.
 */
import type { FanCurve, LogEvent, PumpCurve, Telemetry } from "$client";

/** What the page was opened with: the window's token, and whether to skip motion. */
export interface Session {
  readonly token: string;
  readonly lite: boolean;
}

/** An outline icon on a 24×24 grid: paths and circles, stroked in the text colour. */
export interface Icon {
  readonly paths: readonly string[];
  readonly circles?: readonly { cx: number; cy: number; r: number; filled?: boolean }[];
}

export type SectionId = "overview" | "perf" | "batt" | "fans" | "light" | "dock" | "sys" | "settings";

/** A page in the sidebar. `optional`: shown only while its hardware is there. */
export interface Section {
  readonly id: SectionId;
  readonly name: string;
  readonly sub: string;
  readonly icon: Icon;
  readonly optional?: boolean;
}

export type VizStyle = "gauge" | "bars" | "ramp" | "radial";

/** A way to draw the readings, picked in the title bar. */
export interface Viz {
  readonly id: VizStyle;
  readonly name: string;
  readonly title: string;
  readonly icon: Icon;
}

/** The telemetry figures a graph can follow (the flat, numeric ones). */
export type GraphKey = "package_w" | "cpu_mhz" | "cpu_load_pct" | "gpu_power_w"
  | "gpu_core_mhz" | "gpu_mem_mhz" | "gpu_load_pct" | "cpu_temp_c";

/**
 * One of the Overview's graphs. `max`: a fixed top; `floor`: the least the
 * scale tops out at. `gpu`: read only while a GPU graph is on.
 */
export interface Graph {
  readonly id: string;
  readonly key: GraphKey;
  readonly name: string;
  readonly unit: string;
  readonly max?: number;
  readonly floor?: number;
  readonly gpu?: boolean;
}

/** A big reading on the Overview. `temp`: coloured by the heat thresholds. */
export interface Reading {
  readonly id: "cpu_temp_c" | "gpu_temp_c" | "capacity_pct";
  readonly label: string;
  readonly unit: string;
  readonly max: number;
  readonly temp: boolean;
}

/** The last readings of each graphed figure, oldest first. */
export type History = Readonly<Partial<Record<GraphKey, readonly number[]>>>;

/** A figure from the telemetry, wherever the wire keeps it (top level or sensors). */
export function readFigure(tel: Telemetry, key: string): number | null {
  const top = (tel as Record<string, unknown>)[key];
  const value = top ?? tel.sensors?.[key];
  return typeof value === "number" ? value : null;
}

/** A line saying how a change went: done, or why it wasn't. */
export interface Notice {
  readonly text: string;
  readonly bad?: boolean;
}

/** A setting that didn't take, and the daemon's reason. */
export interface Refusal {
  readonly setting: string;
  readonly error: string;
}

/** How the last write of settings went, for the banner. */
export type ApplyOutcome =
  | { readonly kind: "pending" }
  | { readonly kind: "ok"; readonly applied: number }
  | { readonly kind: "failed"; readonly applied: number; readonly failed: readonly Refusal[] };

/** One of a few, as a button. `refused`: why it can't be picked now. */
export interface Choice {
  readonly id: string;
  readonly name: string;
  readonly title?: string;
  readonly refused?: string;
}

/** Which part of the keyboard a key is in, for selecting by region. */
export type KeyRegion = "frow" | "wasd" | "arrows" | "mods" | "main" | "numpad";

/**
 * A key as the per-key editor draws it. `id` is the visual id the daemon
 * maps to the keyboard's matrix (`f3`, `m2_5`, `p0_1`); `row` the visual row
 * (null on the function row); `grid` where it sits on the quarter-unit grid
 * (null on the function row, which is a plain row of equal keys).
 */
export interface KeyCap {
  readonly id: string;
  readonly label: string;
  readonly region: KeyRegion;
  readonly row: number | null;
  readonly grid: { readonly column: string; readonly row: string } | null;
}

/** How a click on a key changes the selection: just it, it added or taken out, or its whole row. */
export type KeyClick = "only" | "toggle" | "row";

/** The keyboard's view in the Lighting section. */
export type KeyboardTab = "static" | "effect" | "perkey" | "off";

/**
 * What the keyboard's views send, as picked so far. `speed` and the
 * brightness are the page's scale (higher is faster); `effectColor` is the
 * firmware's colour slot.
 */
export interface KeyboardDraft {
  readonly brightness: number;
  readonly save: boolean;
  readonly correct: boolean;
  readonly staticColor: string;
  readonly effect: string;
  readonly effectColor: number;
  readonly speed: number;
}

/** The lightbar as shown: its mode, colour, brightness and speed (the page's scale: higher is faster). */
export interface LightbarDraft {
  readonly mode: string;
  readonly color: string;
  readonly brightness: number;
  readonly speed: number;
}

/** The dock's light as shown: "system", "off" or one of its effects, and the colour for one. */
export interface DockLightDraft {
  readonly effect: string;
  readonly color: string;
}

/**
 * Changes to a dock profile, not saved yet: its fan and pump curves, each
 * null for the system's (nothing sent).
 */
export interface DockDraft {
  name: string;
  fan: FanCurve | null;
  pump: PumpCurve | null;
}

/**
 * A Bluetooth address as typed so far. "empty": nothing, so not pinned;
 * "partial": right so far but not whole; "bad": wrong, and `say` says
 * where; "ok": whole, with `value` the address upper-case.
 */
export interface AddressCheck {
  readonly state: "empty" | "partial" | "bad" | "ok";
  readonly say: string;
  readonly value: string | null;
}

/** Where the statistics pane sits: under the title bar, or under everything. */
export type StatsPlace = "top" | "bottom";

/**
 * The statistics pane's choices, kept in this browser. `items` null is every
 * figure the server offers; `colors` is a group's colour, by its name.
 */
export interface StatsPrefs {
  readonly on: boolean;
  readonly pos: StatsPlace;
  readonly items: readonly string[] | null;
  readonly colors: Readonly<Record<string, string>>;
}

/** A colour a statistics group's box can take; none (`hex` left out) is the pane's own. */
export interface StatColor {
  readonly id: string;
  readonly name: string;
  readonly hex?: string;
}

/**
 * A line in the log pane: one the server logged, or the mark where it
 * restarted. `k` numbers them in order of arrival in this page.
 */
export type LogLine =
  | (LogEvent & { readonly k: number; readonly marker?: false })
  | { readonly k: number; readonly marker: true; readonly msg: string };

// ── the editing kit (lib/edit/) ─────────────────────────────────────────────

/** A point of a curve, as the chart draws it: °C across, 0-100 up. */
export interface CurvePoint {
  readonly t: number;
  readonly y: number;
}

/** A point as the chart shows it: where it is, its tooltip, and whether it moves up and down only. */
export interface ChartPoint extends CurvePoint {
  readonly tip: string;
  readonly fixed?: boolean;
}

/**
 * What a curve chart draws. `path`: straight between points, or held at each
 * point's value until the next (`step`). `steps`: named levels up the side in
 * place of 0-100 %. `floor`: the band below it is shaded as out of bounds.
 * `live`: where the machine is now, drawn as a ring. `readonly`: nothing drags.
 */
export interface CurveSpec {
  readonly points: readonly ChartPoint[];
  readonly path: "line" | "step";
  readonly steps?: readonly string[] | null;
  readonly floor?: number;
  readonly live?: CurvePoint | null;
  readonly readonly?: boolean;
}

/** An item of a right-click menu. `confirm`: it takes a second click, which turns it to this text first. */
export interface MenuItem {
  readonly label: string;
  readonly run: () => void;
  readonly danger?: boolean;
  readonly confirm?: string;
}

/** Where a menu opens, and with what. */
export interface MenuOpen {
  readonly x: number;
  readonly y: number;
  readonly items: readonly MenuItem[];
}

/**
 * The name Add or Rename asks for: what's asked, what the field starts with,
 * and what it's for (`subject`: the profile it starts from or renames, or
 * the mode a preset is added to).
 */
export interface Naming {
  readonly op: "add" | "rename";
  readonly ask: string;
  readonly value: string;
  readonly subject: string;
}

/**
 * Undo, Save or Apply in the action bar. `why`: the reason it can't be used
 * now, '' when it can. `label` renames it; `tip` says what it does.
 */
export interface BarAction {
  readonly why: string;
  readonly run: () => void;
  readonly label?: string;
  readonly tip?: string;
}

/** A profile to pick. `builtin`: the machine's or the dock's own, read-only and drawn apart. */
export interface ProfileChoice extends Choice {
  readonly builtin?: boolean;
}
