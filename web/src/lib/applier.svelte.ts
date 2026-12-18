// SPDX-License-Identifier: MIT
/**
 * Writing settings (/api/apply), shared by every section that writes them,
 * and how the last write went, which the banner shows. The daemon tells every
 * open page what changed, so nothing here reloads the state itself.
 */
import { systemApply, type Applied, type Settings } from "$client";
import type { Client } from "$client/client";
import { failureText } from "./api";
import { APPLIED_SHOWN_MS } from "./consts";
import type { ApplyOutcome } from "./models";

export class Applier {
  outcome = $state.raw<ApplyOutcome | null>(null);

  readonly #client: Client;
  #clear: ReturnType<typeof setTimeout> | undefined;

  constructor(client: Client) {
    this.#client = client;
  }

  /** Writes `settings` and keeps them as the profile; the banner says how it went. */
  async apply(settings: Settings): Promise<void> {
    clearTimeout(this.#clear);
    this.outcome = { kind: "pending" };
    const { data, error } = await systemApply({ client: this.#client, body: { settings, persist: true } });
    this.outcome = data ? outcomeOf(data) : { kind: "failed", applied: 0, failed: [{ setting: "request", error: failureText(error) }] };
    // A success is said briefly; a failure stays until dismissed.
    if (this.outcome.kind === "ok") this.#clear = setTimeout(() => { this.dismiss(); }, APPLIED_SHOWN_MS);
  }

  dismiss(): void {
    this.outcome = null;
  }
}

/** What a reply from /api/apply says: what took and what didn't. */
export function outcomeOf(reply: Applied): ApplyOutcome {
  const applied = reply.changes.filter((c) => c.ok).length;
  const failed = reply.changes.filter((c) => !c.ok).map((c) => ({ setting: c.setting, error: c.error ?? "failed" }));
  if (!reply.ok && !failed.length) failed.push({ setting: "request", error: "refused" });
  return failed.length ? { kind: "failed", applied, failed } : { kind: "ok", applied };
}
