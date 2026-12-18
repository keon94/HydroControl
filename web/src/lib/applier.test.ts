// SPDX-License-Identifier: MIT
import { describe, expect, it } from "vitest";
import { outcomeOf } from "./applier.svelte";

describe("outcomeOf", () => {
  it("counts what took", () => {
    const changes = [{ setting: "fn_lock", was: false, now: true, ok: true }];
    expect(outcomeOf({ ok: true, changes, state: {} })).toEqual({ kind: "ok", applied: 1 });
  });

  it("lists what didn't, with the daemon's reason", () => {
    const changes = [
      { setting: "fn_lock", was: false, now: true, ok: true },
      { setting: "ac_auto_boot", was: true, now: false, ok: false, error: "EINVAL" },
    ];
    expect(outcomeOf({ ok: false, changes, state: {} }))
      .toEqual({ kind: "failed", applied: 1, failed: [{ setting: "ac_auto_boot", error: "EINVAL" }] });
  });

  it("a refusal with no change still fails", () => {
    expect(outcomeOf({ ok: false, changes: [], state: {} }))
      .toEqual({ kind: "failed", applied: 0, failed: [{ setting: "request", error: "refused" }] });
  });
});
