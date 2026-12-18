// SPDX-License-Identifier: MIT
/**
 * The daemon as the page sees it: its last replies, kept as reactive state.
 *
 * A `.svelte.ts` module may use runes, so the fields below declared with
 * `$state` are watched: a component that reads `daemon.tel` is redrawn when
 * a new reading replaces it, and only then. `$state.raw` is watched by
 * replacement only (not deep), which fits replies that are swapped whole.
 *
 * Telemetry is asked for once per sampling interval. The daemon has no push
 * channel for it yet; when it does (it streams its log already), the loop in
 * `#schedule` becomes a subscription.
 */
import {
  dockStatus, performancePresets, systemHealth, systemState, systemTelemetry,
  type Health, type PresetListing, type StateReply, type Telemetry,
} from "$client";
import type { Client } from "$client/client";
import { connectApi } from "./api";
import { GRAPHS, HISTORY_LENGTH, POLL_MS_DEFAULT } from "./consts";
import { readFigure, type GraphKey, type History, type Session } from "./models";

/** What the polls compare to notice a change made elsewhere. */
interface Seen {
  presetSeq?: number | null;
  cooling?: string | null;
  ui?: string;
}

export interface DaemonOptions {
  readonly session: Session;
  /** Whether the next reading should include the GPU's figures (they can wake it). */
  readonly wantGpu: () => boolean;
}

export class Daemon {
  tel = $state.raw<Telemetry>({});
  reply = $state.raw<StateReply | null>(null);
  health = $state.raw<Health | null>(null);
  presets = $state.raw<PresetListing | null>(null);
  dockRunning = $state(false);
  history = $state.raw<History>({});
  offline = $state(false);
  readOnly = $state(false);

  readonly #client: Client;
  readonly #wantGpu: () => boolean;
  #seen: Seen = {};
  #timer: ReturnType<typeof setTimeout> | undefined;

  constructor(options: DaemonOptions) {
    this.#wantGpu = options.wantGpu;
    this.readOnly = !options.session.token;
    this.#client = connectApi(options.session, { onReadOnly: () => { this.readOnly = true; } });
  }

  /** Reads everything once, then follows the telemetry. */
  start(): void {
    void this.refresh().then(() => {
      this.#schedule(0);
    });
  }

  stop(): void {
    clearTimeout(this.#timer);
  }

  /** How often the daemon samples: the faster of its two sources. */
  get pollMs(): number {
    const m = this.reply?.monitoring;
    return m ? Math.min(m.ec.ms, m.kernel.ms) : POLL_MS_DEFAULT;
  }

  /** Reads the state, health, presets and dock: what changes rarely. */
  async refresh(): Promise<void> {
    const client = this.#client;
    const { data } = await systemState({ client });
    if (!data) {
      this.offline = true;
      return;
    }
    this.#followBuild(data.ui);
    this.reply = data;
    const [health, presets, dock] = await Promise.all([
      systemHealth({ client }), performancePresets({ client }), dockStatus({ client })]);
    this.health = health.data ?? null;
    this.presets = presets.data ?? null;
    this.dockRunning = dock.data?.running ?? false;
  }

  /** The next telemetry, `delay` ms from now, and the one after it. */
  #schedule(delay: number): void {
    this.#timer = setTimeout(() => {
      void this.#poll().finally(() => {
        this.#schedule(this.pollMs);
      });
    }, delay);
  }

  async #poll(): Promise<void> {
    const query = this.#wantGpu() ? { gpu: 1 } : {};
    const { data } = await systemTelemetry({ client: this.#client, query });
    this.offline = !data;
    if (!data) return;
    this.tel = data;
    this.history = appendHistory({ history: this.history, tel: data });
    this.#followChanges(data);
  }

  /** A preset put in force elsewhere (the button, the tray) or the dock coming or going. */
  #followChanges(tel: Telemetry): void {
    const was = this.#seen;
    this.#seen = { ...was, presetSeq: tel.preset_seq, cooling: tel.cooling };
    const changed = (was.presetSeq !== undefined && was.presetSeq !== tel.preset_seq)
      || (was.cooling !== undefined && was.cooling !== tel.cooling);
    if (changed) void this.refresh();
  }

  /**
   * The daemon serves a different page than this one: an update landed while
   * the window was open. Nothing here can be half-edited yet, so it reloads.
   */
  #followBuild(ui: string): void {
    if (this.#seen.ui === undefined) this.#seen.ui = ui;
    else if (this.#seen.ui !== ui) location.reload();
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
