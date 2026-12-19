// SPDX-License-Identifier: MIT
import { describe, expect, it } from "vitest";
import type { LogEvent } from "$client";
import { LOG_MAIN_MIN, LOG_MAX, LOG_W_MIN, LOG_W_STEP } from "../lib/consts";
import type { LogLine } from "../lib/models";
import { appendLines, atEnd, clampLogWidth, countText, highlight, lineParts, matchesLine, widthStep } from "./logs";

function event(over: Partial<LogEvent> = {}): LogEvent {
  return { seq: 1, t: 0, level: "INFO", name: "openchassis.server", msg: "started", run: "a", ...over };
}

describe("appendLines", () => {
  it("numbers each line after the last", () => {
    const r = appendLines({ lines: [], batch: [event(), event({ seq: 2 })], run: "", k: 0 });
    expect(r.lines.map((l) => l.k)).toEqual([1, 2]);
    expect(r).toMatchObject({ run: "a", k: 2 });
  });

  it("marks where the server restarted", () => {
    const r = appendLines({ lines: [], batch: [event({ run: "b" })], run: "a", k: 4 });
    expect(r.added).toEqual([{ k: 5, marker: true, msg: "— the server restarted —" }, { ...event({ run: "b" }), k: 6 }]);
  });

  it("keeps the newest LOG_MAX", () => {
    const lines: LogLine[] = Array.from({ length: LOG_MAX }, (_, i) => ({ ...event(), k: i + 1 }));
    const r = appendLines({ lines, batch: [event()], run: "a", k: LOG_MAX });
    expect(r.lines).toHaveLength(LOG_MAX);
    expect(r.lines[0]?.k).toBe(2);
    expect(r.lines.at(-1)?.k).toBe(LOG_MAX + 1);
  });
});

describe("search", () => {
  const line: LogLine = { ...event({ level: "WARNING", name: "openchassis.fans", msg: "Fan stalled" }), k: 1 };
  const mark: LogLine = { k: 2, marker: true, msg: "— the server restarted —" };

  it("matches the level, the logger or the message, in any case", () => {
    expect(matchesLine(line, "warn")).toBe(true);
    expect(matchesLine(line, "FANS")).toBe(true);
    expect(matchesLine(line, "stall")).toBe(true);
    expect(matchesLine(line, "pump")).toBe(false);
  });

  it("shows a restart's mark only with no search", () => {
    expect(matchesLine(mark, "")).toBe(true);
    expect(matchesLine(mark, "server")).toBe(false);
  });

  it("marks every occurrence, keeping the text's own case", () => {
    expect(highlight("Fan fan FAN", "fan").filter((p) => p.hit).map((p) => p.text)).toEqual(["Fan", "fan", "FAN"]);
    expect(highlight("a <b> a", "<b>")).toEqual([
      { text: "a ", hit: false }, { text: "<b>", hit: true }, { text: " a", hit: false }]);
  });

  it("leaves the text whole with no search", () => {
    expect(highlight("x", "")).toEqual([{ text: "x", hit: false }]);
  });

  it("counts the lines, or those that match, then the connection", () => {
    const lines = [line, mark, { ...event({ msg: "ok" }), k: 3 }];
    expect(countText({ lines, query: "", status: "live" })).toBe("2 lines · live");
    expect(countText({ lines, query: "fan", status: "" })).toBe("1 of 2 lines match");
  });
});

describe("lineParts", () => {
  it("drops INFO and the package's prefix", () => {
    expect(lineParts(event())).toMatchObject({ level: "", name: "server" });
    expect(lineParts(event({ level: "ERROR", name: "uvicorn" }))).toMatchObject({ level: "ERROR", name: "uvicorn" });
  });
});

describe("following", () => {
  it("is at the end within a few px of it", () => {
    expect(atEnd({ scrollHeight: 1000, scrollTop: 590, clientHeight: 400 })).toBe(true);
    expect(atEnd({ scrollHeight: 1000, scrollTop: 500, clientHeight: 400 })).toBe(false);
  });
});

describe("the pane's width", () => {
  it("is never below LOG_W_MIN", () => {
    expect(clampLogWidth({ width: 10, viewport: 1600, side: 240 })).toBe(LOG_W_MIN);
  });

  it("leaves the content LOG_MAIN_MIN beside the sidebar", () => {
    expect(clampLogWidth({ width: 5000, viewport: 1600, side: 240 })).toBe(1600 - 240 - LOG_MAIN_MIN);
  });

  it("keeps a width in between, rounded", () => {
    expect(clampLogWidth({ width: 400.6, viewport: 1600, side: 240 })).toBe(401);
  });

  it("in a window too narrow for both, the pane keeps its least", () => {
    expect(clampLogWidth({ width: 400, viewport: 700, side: 240 })).toBe(LOG_W_MIN);
  });

  it("widens with the left arrow, narrows with the right", () => {
    expect(widthStep("ArrowLeft")).toBe(LOG_W_STEP);
    expect(widthStep("ArrowRight")).toBe(-LOG_W_STEP);
    expect(widthStep("ArrowUp")).toBeNull();
  });
});
