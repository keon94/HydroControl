// SPDX-License-Identifier: MIT
/**
 * The server's log, as the log pane holds it.
 *
 * The server keeps its last LOG_MAX lines and streams them, then each new
 * one as it is logged (/api/logs/stream). The route is guarded like a
 * change: the client sends the token in its header, never in the URL, which
 * would land in the request log. A stream that broke is opened again after
 * LOG_RETRY_MS, resuming after the last line had, so the lines kept here
 * outlive the pane being hidden.
 *
 * `follow` is set by what the reader does (back to the end, or away from
 * it), not measured as lines arrive: a smooth scroll's first frames are
 * still near the end, and a line arriving then would snap it back down.
 */
import { logstreamStream, type LogEvent } from "$client";
import type { Client } from "$client/client";
import { LOG_RETRY_MS } from "../lib/consts";
import type { LogLine } from "../lib/models";
import { appendLines, matchesLine } from "./logs";

const REFUSED = "refused: the window holds a stale token, reopen the app";

export class LogFeed {
  lines = $state.raw<readonly LogLine[]>([]);
  /** How the stream stands: connecting, live, reconnecting, refused. */
  status = $state("");
  /** The search: only the lines that match it show. */
  query = $state("");
  /** Whether the newest line is kept in view. */
  follow = $state(true);
  /** Whether lines that would show came while the reader was away from the end. */
  unseen = $state(false);

  readonly #client: Client;
  #abort: AbortController | null = null;
  #pending: LogEvent[] = [];
  #run = "";
  #last = "";
  #k = 0;

  constructor(client: Client) {
    this.#client = client;
  }

  /** Reads the log from after the last line had, until closed. */
  open(): void {
    if (this.#abort) return;
    const abort = new AbortController();
    this.#abort = abort;
    void this.#follow(abort.signal);
  }

  close(): void {
    this.#abort?.abort();
    this.#abort = null;
  }

  /** Shows only the lines that match `query`, from the newest. */
  search(query: string): void {
    this.query = query;
    this.toEnd();
  }

  /** Back to the newest line, and keep it in view. */
  toEnd(): void {
    this.follow = true;
    this.unseen = false;
  }

  /** The reader went back through the lines: stop keeping the newest in view. */
  away(): void {
    this.follow = false;
  }

  async #follow(signal: AbortSignal): Promise<void> {
    const stopped = (): boolean => signal.aborted;
    while (!stopped()) {
      const refused = await this.#read(signal);
      if (stopped()) return;
      if (refused) {
        this.status = REFUSED;
        this.#abort = null;
        return;
      }
      // The server went (a restart): pick up where it left off once it's back.
      this.status = "disconnected, reconnecting…";
      await new Promise((resolve) => setTimeout(resolve, LOG_RETRY_MS));
    }
  }

  /** Reads the stream once, to its end; says whether the token was refused. */
  async #read(signal: AbortSignal): Promise<boolean> {
    this.status = "connecting…";
    let refused = false;
    const { stream } = await logstreamStream({
      client: this.#client, signal, sseMaxRetryAttempts: 1,
      query: this.#last ? { after: this.#last } : undefined,
      fetch: async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
        const response = await globalThis.fetch(input, init);
        refused = response.status === 403;
        if (response.ok) this.status = "live";
        return response;
      },
      onSseEvent: ({ id }) => { if (id) this.#last = id; },
    });
    try {
      for await (const event of stream) this.#take(event);
    } catch {
      // aborted: the caller sees it
    }
    return refused;
  }

  /** Holds `event` until the chunk it came in is read, then adds them all at once. */
  #take(event: LogEvent): void {
    this.#pending.push(event);
    if (this.#pending.length === 1) setTimeout(() => { this.#flush(); }, 0);
  }

  #flush(): void {
    const next = appendLines({ lines: this.lines, batch: this.#pending, run: this.#run, k: this.#k });
    this.#pending = [];
    this.lines = next.lines;
    this.#run = next.run;
    this.#k = next.k;
    if (!this.follow && next.added.some((l) => matchesLine(l, this.query))) this.unseen = true;
  }
}
