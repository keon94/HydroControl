// SPDX-License-Identifier: MIT
/** The firmware gate's words, apart from the dialog that says them. */
import type { Versions } from "$client";

/** Each part's version, as "EC 1.07 and BIOS 1.10"; `missing` for one that couldn't be read. */
export function versionsText(versions: Versions | undefined, missing: string): string {
  return Object.entries(versions ?? {})
    .map(([part, v]) => `${part.toUpperCase()} ${typeof v === "string" && v ? v : missing}`)
    .join(" and ");
}

/** Why an answer didn't go through: the token's refusal, the service's error, or silence. */
export function gateFailure(reply: unknown): string {
  if (typeof reply !== "object" || reply === null) return "The service did not answer.";
  if ("token" in reply && reply.token === false) return "Only the HydroControl app can answer this.";
  if ("error" in reply && typeof reply.error === "string" && reply.error) return reply.error;
  return "The service did not answer.";
}
