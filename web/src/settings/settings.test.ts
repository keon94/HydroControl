// SPDX-License-Identifier: MIT
import { describe, expect, it } from "vitest";
import type { Monitoring } from "$client";
import { MONITOR_SOURCES, monitorChoice, monitorDone, monitorRows, readsGpu } from "./settings";

const MONITORING: Monitoring = {
  ec: { ms: 1000, min_ms: 500, max_ms: 10000, default_ms: 1000 },
  kernel: { ms: 250, min_ms: 100, max_ms: 10000, default_ms: 1000 },
};

describe("monitoring", () => {
  it("sets each of the daemon's two sources", () => {
    expect(MONITOR_SOURCES.map((s) => s.id)).toEqual(["ec", "kernel"]);
  });

  it("a row per source with its interval, none until the daemon said", () => {
    expect(monitorRows(MONITORING).map((r) => [r.source.name, r.interval.ms])).toEqual([["EC", 1000], ["Kernel", 250]]);
    expect(monitorRows(null)).toEqual([]);
  });

  it("asks for the one source changed, leaving the other", () => {
    expect(monitorChoice({ source: "kernel", ms: 500 })).toEqual({ kernel: 500 });
  });

  it("says what was set", () => {
    expect(monitorDone({ source: "ec", ms: 2000 })).toBe("EC: every 2000 ms");
  });
});

describe("readsGpu", () => {
  it("warns only when a shown figure is the GPU's", () => {
    const stat = { id: "x", group: "GPU", label: "X", why: "" };
    expect(readsGpu([{ ...stat, needs: "gpu" }])).toBe(true);
    expect(readsGpu([{ ...stat, needs: "ec" }])).toBe(false);
  });
});
