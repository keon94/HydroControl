// SPDX-License-Identifier: MIT
/**
 * The Settings section's one write to the daemon: how often each source is
 * read. The rest of the section is this browser's choices (Prefs).
 */
import { systemSetMonitoring } from "$client";
import { noticeOf } from "../lib/api";
import type { Daemon } from "../lib/daemon.svelte";
import type { Notice } from "../lib/models";
import { monitorChoice, monitorDone, type MonitorSourceId } from "./settings";

export class SettingsPage {
  /** How the last interval set went. */
  notice = $state<Notice | null>(null);

  readonly #daemon: Daemon;

  constructor(daemon: Daemon) {
    this.#daemon = daemon;
  }

  /**
   * Reads `source` every `ms` from now on; says whether it went through. The
   * daemon's state, with the intervals, is fetched again on its word.
   */
  async setMonitoring(args: { source: MonitorSourceId; ms: number }): Promise<boolean> {
    const { data, error } = await systemSetMonitoring({ client: this.#daemon.client, body: monitorChoice(args) });
    const ok = !!data?.ok;
    this.notice = noticeOf({ ok, done: monitorDone(args), error: error ?? data });
    return ok;
  }
}
