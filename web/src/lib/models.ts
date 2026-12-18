// SPDX-License-Identifier: MIT
/**
 * The page's own records: what it shows and how, as opposed to what the
 * daemon says (those shapes are the generated client's, `$client`).
 * The TypeScript counterpart of a Python `models.py`.
 */
import type { Telemetry } from "$client";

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

export type SectionId = "overview" | "perf" | "batt" | "fans" | "light" | "lpp" | "sys" | "settings";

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
