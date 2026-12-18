// SPDX-License-Identifier: MIT
/**
 * The one stream the page reads (/api/events).
 *
 * The daemon decides when there is something to say: the readings once a
 * sample, at the interval picked in Settings, and which parts of the machine
 * changed. This class keeps that connection open and hands each event to
 * its Dispatcher (./dispatch.ts), where whoever wants it subscribed: by kind
 * (`on`), or by the parts it names (`onChanged`). Each subscription returns
 * its own undo, which is what a Svelte `$effect` wants as its cleanup:
 *
 *     $effect(() => daemon.events.onChanged(["fans"], () => { void load(); }));
 *
 * The generated client reconnects after a dropped connection; a stream the
 * daemon ended (it stopped) is opened again here.
 */
import { eventsStream } from "$client";
import type { Client } from "$client/client";
import { STREAM_RETRY_MS } from "./consts";
import { Dispatcher, type EventKind, type EventOf, type StreamQuery, type Topic } from "./dispatch";

export class EventStream {
  /** Whether the daemon can't be reached: no event since the stream broke. */
  offline = $state(false);

  readonly #client: Client;
  readonly #dispatcher = new Dispatcher();
  #abort: AbortController | null = null;
  #query = "";

  constructor(client: Client) {
    this.#client = client;
  }

  /** Calls `handler` with each event of `kind`; returns the undo. */
  on<K extends EventKind>(kind: K, handler: (event: EventOf<K>) => void): () => void {
    return this.#dispatcher.on(kind, handler);
  }

  /** Calls `handler` when any of `topics` changed (and on connecting); returns the undo. */
  onChanged(topics: readonly Topic[], handler: (cause: string) => void): () => void {
    return this.#dispatcher.onChanged(topics, handler);
  }

  /** Opens the stream for `query`, or keeps the open one if it was for the same. */
  open(query: StreamQuery): void {
    const key = JSON.stringify(query);
    if (this.#abort && key === this.#query) return;
    this.close();
    this.#query = key;
    const abort = new AbortController();
    this.#abort = abort;
    void this.#follow(query, abort.signal);
  }

  close(): void {
    this.#abort?.abort();
    this.#abort = null;
  }

  /** Reads events until aborted; a stream the daemon ended is opened again. */
  async #follow(query: StreamQuery, signal: AbortSignal): Promise<void> {
    const stopped = (): boolean => signal.aborted;
    while (!stopped()) {
      const { stream } = await eventsStream({
        client: this.#client, query, signal, sseMaxRetryDelay: STREAM_RETRY_MS,
        onSseError: () => { if (!stopped()) this.offline = true; },
      });
      try {
        for await (const event of stream) {
          this.offline = false;
          this.#dispatcher.dispatch(event);
        }
      } catch {
        // aborted: the loop's condition ends it
      }
      if (stopped()) return;
      this.offline = true;
      await new Promise((resolve) => setTimeout(resolve, STREAM_RETRY_MS));
    }
  }
}
