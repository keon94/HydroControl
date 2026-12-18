// SPDX-License-Identifier: MIT
/**
 * The daemon as the page sees it: its last replies, kept as reactive state.
 *
 * A `.svelte.ts` module may use runes, so the fields below declared with
 * `$state` are watched: a component that reads `daemon.tel` is redrawn when
 * a new reading replaces it, and only then. `$state.raw` is watched by
 * replacement only (not deep), which fits replies that are swapped whole.
 *
 * Nothing here asks on a timer. The daemon's stream (`events`) brings the
 * readings and says which parts changed; this class fetches those parts
 * again. A section follows its own parts the same way, through `events`.
 */
import {
  dockStatus, performancePresets, systemHealth, systemState, systemStatsCatalog,
  type Health, type PresetListing, type StateReply, type StatRow, type StatsCatalog, type Telemetry,
} from "$client";
import type { Client } from "$client/client";
import { SvelteSet } from "svelte/reactivity";
import { connectApi } from "./api";
import { Applier } from "./applier.svelte";
import { GRAPHS, HISTORY_LENGTH, SAMPLE_MS_DEFAULT } from "./consts";
import { readFigure, type GraphKey, type History, type Session } from "./models";
import { EventStream } from "./stream.svelte";

export class Daemon {
  tel = $state.raw<Telemetry>({});
  reply = $state.raw<StateReply | null>(null);
  health = $state.raw<Health | null>(null);
  presets = $state.raw<PresetListing | null>(null);
  dockRunning = $state(false);
  history = $state.raw<History>({});
  readOnly = $state(false);
  /** The figures the statistics pane can show: fetched once. */
  statsCatalog = $state.raw<StatsCatalog | null>(null);
  /** The shown figures as the stream last told them, by id. */
  statRows = $state.raw<Readonly<Record<string, StatRow>>>({});
  /** The daemon serves a newer page; this one reloads once nothing here is half-edited. */
  stale = $state(false);

  /** Whether the page was opened with the window's token (the log needs it). */
  readonly hasToken: boolean;
  /** The daemon's stream: subscribe to what it says. */
  readonly events: EventStream;
  /** The generated client, set up for this page: pass it as `{ client }`. */
  readonly client: Client;
  /** Writes settings, and keeps how the last write went. */
  readonly applier: Applier;
  #ui: string | undefined;
  readonly #holds = new SvelteSet<() => boolean>();

  constructor(session: Session) {
    this.hasToken = !!session.token;
    this.readOnly = !session.token;
    this.client = connectApi(session, { onReadOnly: () => { this.readOnly = true; } });
    this.events = new EventStream(this.client);
    this.applier = new Applier(this.client);
    this.events.on("telemetry", ({ telemetry }) => { this.#took(telemetry); });
    this.events.on("stats", ({ stats }) => { this.statRows = Object.fromEntries(stats.rows.map((r) => [r.id, r])); });
    this.events.onChanged(["system"], () => { void this.#loadState(); });
    this.events.onChanged(["system"], () => { if (!this.statsCatalog) void this.#loadCatalog(); });
    this.events.onChanged(["performance"], () => { void this.#loadPresets(); });
    this.events.onChanged(["dock"], () => { void this.#loadDock(); });
  }

  /** Whether the daemon can't be reached. */
  get offline(): boolean {
    return this.events.offline;
  }

  /** Whether anything on the page is half-edited, by what each editing page says. */
  get unsaved(): boolean {
    return [...this.#holds].some((unsaved) => unsaved());
  }

  /** Keeps the page from reloading while `unsaved()` says so; returns the undo. */
  holdReload(unsaved: () => boolean): () => void {
    this.#holds.add(unsaved);
    return () => { this.#holds.delete(unsaved); };
  }

  /**
   * Takes the presets a preset route answered with, so the page shows them
   * at once rather than on the next fetch the stream asks for.
   */
  tookPresets(edited: Pick<PresetListing, "presets" | "on_power" | "applied">): void {
    const was = this.presets;
    if (was) this.presets = { ...was, presets: edited.presets, on_power: edited.on_power, applied: edited.applied ?? was.applied };
  }

  /** How often the daemon samples: the faster of its two sources. */
  get sampleMs(): number {
    const m = this.reply?.monitoring;
    return m ? Math.min(m.ec.ms, m.kernel.ms) : SAMPLE_MS_DEFAULT;
  }

  #took(tel: Telemetry): void {
    this.tel = tel;
    this.history = appendHistory({ history: this.history, tel });
  }

  async #loadState(): Promise<void> {
    const client = this.client;
    const [state, health] = await Promise.all([systemState({ client }), systemHealth({ client })]);
    if (state.data) {
      this.#followBuild(state.data.ui);
      this.reply = state.data;
    }
    this.health = health.data ?? this.health;
  }

  async #loadCatalog(): Promise<void> {
    const { data } = await systemStatsCatalog({ client: this.client });
    this.statsCatalog = data ?? this.statsCatalog;
  }

  async #loadPresets(): Promise<void> {
    const { data } = await performancePresets({ client: this.client });
    this.presets = data ?? this.presets;
  }

  async #loadDock(): Promise<void> {
    const { data } = await dockStatus({ client: this.client });
    this.dockRunning = data?.running ?? false;
  }

  /**
   * The daemon serves a different page than this one: an update landed while
   * the window was open. It reloads, unless something here is half-edited;
   * then it's `stale`, the banner offers it, and it happens once the edit is done.
   */
  #followBuild(ui: string): void {
    if (this.#ui === undefined) this.#ui = ui;
    else if (this.#ui !== ui) {
      if (this.unsaved) this.stale = true;
      else location.reload();
    }
  }
}

/** The history with `tel`'s figures added, each kept to its last HISTORY_LENGTH. */
function appendHistory(args: { history: History; tel: Telemetry }): History {
  const next: Partial<Record<GraphKey, readonly number[]>> = { ...args.history };
  for (const { key } of GRAPHS) {
    const value = readFigure(args.tel, key);
    if (value === null) continue;
    next[key] = [...(next[key] ?? []), value].slice(-HISTORY_LENGTH);
  }
  return next;
}
