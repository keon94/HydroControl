// SPDX-License-Identifier: MIT
/**
 * The display choices kept in this browser: how readings are drawn, which
 * graphs are on, the statistics pane and the log pane. Preferences, not settings -- they never reach the daemon and
 * never show as drift. Every storage access is guarded: where storage is
 * blocked the page still draws, with the defaults.
 */
import type { StatInfo } from "$client";
import { GRAPHS, GRAPHS_DEFAULT, STORAGE, VIZ } from "./consts";
import type { StatsPlace, StatsPrefs, VizStyle } from "./models";
import { parseStats, tintedColors, toggledStats } from "./stats";

const VIZ_DEFAULT: VizStyle = "bars";

export class Prefs {
  viz = $state<VizStyle>(loadViz());
  graphs = $state<string[]>(loadGraphs());
  stats = $state.raw<StatsPrefs>(parseStats(recall(STORAGE.stats)));
  showLogs = $state(recall(STORAGE.showLogs) === "1");
  /** The log pane's width in px, as its edge was dragged; null is the stylesheet's. */
  logWidth = $state<number | null>(loadWidth());

  /** Draws the readings in `style` from now on. */
  pickViz(style: VizStyle): void {
    this.viz = style;
    store(STORAGE.viz, style);
  }

  /** Turns graph `id` on if it was off, off if it was on. */
  toggleGraph(id: string): void {
    this.graphs = this.graphs.includes(id) ? this.graphs.filter((g) => g !== id) : [...this.graphs, id];
    store(STORAGE.graphs, JSON.stringify(this.graphs));
  }

  /** Shows the statistics pane, or hides it. */
  showStats(on: boolean): void {
    this.#keepStats({ ...this.stats, on });
  }

  /** Puts the statistics pane under the title bar, or under everything. */
  placeStats(pos: StatsPlace): void {
    this.#keepStats({ ...this.stats, pos });
  }

  /** Turns figure `id` on if it was off, off if it was on; `offered` is the server's catalogue. */
  toggleStat(id: string, offered: readonly StatInfo[]): void {
    this.#keepStats({ ...this.stats, items: toggledStats({ prefs: this.stats, offered, id }) });
  }

  /** Draws `group`'s box in colour `color` (a STAT_COLORS id). */
  tintStats(group: string, color: string): void {
    this.#keepStats({ ...this.stats, colors: tintedColors({ prefs: this.stats, group, color }) });
  }

  /** Shows the log pane, or hides it. */
  setShowLogs(on: boolean): void {
    this.showLogs = on;
    store(STORAGE.showLogs, on ? "1" : "0");
  }

  /** Keeps the log pane's width; null goes back to the stylesheet's. */
  setLogWidth(width: number | null): void {
    this.logWidth = width;
    if (width === null) forget(STORAGE.logsWidth);
    else store(STORAGE.logsWidth, String(width));
  }

  #keepStats(stats: StatsPrefs): void {
    this.stats = stats;
    store(STORAGE.stats, JSON.stringify(stats));
  }
}

function loadViz(): VizStyle {
  const saved = recall(STORAGE.viz);
  return VIZ.find((v) => v.id === saved)?.id ?? VIZ_DEFAULT;
}

function loadGraphs(): string[] {
  try {
    const saved: unknown = JSON.parse(recall(STORAGE.graphs) ?? "null");
    if (Array.isArray(saved)) return GRAPHS.filter((g) => saved.includes(g.id)).map((g) => g.id);
  } catch {
    // Unreadable: the defaults.
  }
  return [...GRAPHS_DEFAULT];
}

function loadWidth(): number | null {
  const width = Number(recall(STORAGE.logsWidth));
  return width > 0 ? width : null;
}

function recall(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function store(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    // Blocked: the choice lasts until the page closes.
  }
}

function forget(key: string): void {
  try {
    localStorage.removeItem(key);
  } catch {
    // Blocked: nothing was kept.
  }
}
