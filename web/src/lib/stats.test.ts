// SPDX-License-Identifier: MIT
import { describe, expect, it } from "vitest";
import type { StatInfo } from "$client";
import { STAT_COLORS } from "./consts";
import type { StatsPrefs } from "./models";
import {
  groupStats, parseStats, STATS_DEFAULT, statsOn, statsQuery, statsShown, tintedColors, tintOf, toggledStats,
} from "./stats";

function stat(id: string, group: string): StatInfo {
  return { id, group, label: id.toUpperCase(), why: "", needs: "" };
}

const OFFERED: StatInfo[] = [stat("cpu_temp", "CPU"), stat("cpu_w", "CPU"), stat("gpu_clk", "GPU"), stat("fan", "Fans")];
const ON: StatsPrefs = { ...STATS_DEFAULT, on: true };

describe("parseStats", () => {
  it("reads the old page's choices", () => {
    const raw = JSON.stringify({ on: true, pos: "bottom", items: ["fan"], colors: { CPU: "red" } });
    expect(parseStats(raw)).toEqual({ on: true, pos: "bottom", items: ["fan"], colors: { CPU: "red" } });
  });

  it("drops a colour no longer offered, and anything but top or bottom is top", () => {
    const raw = JSON.stringify({ on: 1, pos: "left", colors: { CPU: "mauve", GPU: "blue" } });
    expect(parseStats(raw)).toEqual({ on: true, pos: "top", items: null, colors: { GPU: "blue" } });
  });

  it("is the default when nothing, or nothing readable, was kept", () => {
    expect(parseStats(null)).toEqual(STATS_DEFAULT);
    expect(parseStats("{nope")).toEqual(STATS_DEFAULT);
    expect(parseStats("3")).toEqual(STATS_DEFAULT);
  });
});

describe("which figures show", () => {
  it("every one offered until any was picked", () => {
    expect(statsOn({ prefs: ON, offered: OFFERED })).toEqual(["cpu_temp", "cpu_w", "gpu_clk", "fan"]);
  });

  it("only those picked, in the server's order", () => {
    const prefs = { ...ON, items: ["fan", "cpu_temp"] };
    expect(statsShown({ prefs, offered: OFFERED }).map((s) => s.id)).toEqual(["cpu_temp", "fan"]);
  });

  it("none while the pane is off", () => {
    expect(statsShown({ prefs: STATS_DEFAULT, offered: OFFERED })).toEqual([]);
  });

  it("groups them, leaving out a group with none shown", () => {
    const shown = statsShown({ prefs: { ...ON, items: ["cpu_w", "fan"] }, offered: OFFERED });
    expect(groupStats({ groups: ["CPU", "GPU", "Fans"], shown }).map((g) => [g.group, g.stats.map((s) => s.id)]))
      .toEqual([["CPU", ["cpu_w"]], ["Fans", ["fan"]]]);
  });

  it("asks the stream for the shown ones, or nothing", () => {
    expect(statsQuery(OFFERED.slice(0, 2))).toBe("cpu_temp,cpu_w");
    expect(statsQuery([])).toBeUndefined();
  });
});

describe("toggledStats", () => {
  it("the first pick turns one off from all of them", () => {
    expect(toggledStats({ prefs: ON, offered: OFFERED, id: "cpu_w" })).toEqual(["cpu_temp", "gpu_clk", "fan"]);
  });

  it("turns an off one on, at the end", () => {
    expect(toggledStats({ prefs: { ...ON, items: ["fan"] }, offered: OFFERED, id: "cpu_temp" })).toEqual(["fan", "cpu_temp"]);
  });
});

describe("the groups' colours", () => {
  it("Plain is first, and every other a hex colour", () => {
    expect(STAT_COLORS[0]).toEqual({ id: "plain", name: "Plain" });
    expect(STAT_COLORS.slice(1).every((c) => /^#[0-9a-f]{6}$/.test(c.hex ?? ""))).toBe(true);
  });

  it("sets a group's, and Plain removes it", () => {
    const red = tintedColors({ prefs: ON, group: "CPU", color: "red" });
    expect(red).toEqual({ CPU: "red" });
    expect(tintedColors({ prefs: { ...ON, colors: red }, group: "CPU", color: "plain" })).toEqual({});
  });

  it("draws a group in its colour's hex, or the pane's own", () => {
    const prefs = { ...ON, colors: { CPU: "teal" } };
    expect(tintOf({ prefs, group: "CPU" })).toBe("#12a594");
    expect(tintOf({ prefs, group: "GPU" })).toBeNull();
  });
});
