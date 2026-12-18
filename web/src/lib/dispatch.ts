// SPDX-License-Identifier: MIT
/**
 * The fan-out of the daemon's events: who wants which. Plain TypeScript, no
 * reactivity -- the handlers are the ones that change reactive state.
 */
import type { EventsStreamData, EventsStreamResponses } from "$client";

export type StreamEvent = EventsStreamResponses[200];
export type EventKind = StreamEvent["kind"];
export type EventOf<K extends EventKind> = Extract<StreamEvent, { kind: K }>;
export type Topic = EventOf<"changed">["topics"][number];
export type StreamQuery = NonNullable<EventsStreamData["query"]>;

type Handler = (event: StreamEvent) => void;

export class Dispatcher {
  readonly #handlers = new Map<EventKind, Set<Handler>>();

  /** Calls `handler` with each event of `kind`; returns the undo. */
  on<K extends EventKind>(kind: K, handler: (event: EventOf<K>) => void): () => void {
    const set = this.#handlers.get(kind) ?? new Set<Handler>();
    this.#handlers.set(kind, set);
    const wrapped = handler as Handler;
    set.add(wrapped);
    return () => { set.delete(wrapped); };
  }

  /** Calls `handler` when any of `topics` changed (and on connecting); returns the undo. */
  onChanged(topics: readonly Topic[], handler: (cause: string) => void): () => void {
    return this.on("changed", (event) => {
      if (event.topics.some((t) => topics.includes(t))) handler(event.cause);
    });
  }

  /** Hands `event` to everyone who wants its kind. */
  dispatch(event: StreamEvent): void {
    for (const handler of this.#handlers.get(event.kind) ?? []) handler(event);
  }
}
