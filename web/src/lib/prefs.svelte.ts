// SPDX-License-Identifier: MIT
/**
 * The display choices kept in this browser: how readings are drawn and which
 * graphs are on. Preferences, not settings -- they never reach the daemon and
 * never show as drift. Every storage access is guarded: where storage is
 * blocked the page still draws, with the defaults.
 */
import { GRAPHS, GRAPHS_DEFAULT, STORAGE, VIZ } from "./consts";
import type { VizStyle } from "./models";

const VIZ_DEFAULT: VizStyle = "bars";

export class Prefs {
  viz = $state<VizStyle>(loadViz());
  graphs = $state<string[]>(loadGraphs());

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
