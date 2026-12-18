// SPDX-License-Identifier: MIT
import { describe, expect, it } from "vitest";
import { EditState } from "./editing.svelte";
import { isMenuKey, menuAt, nextItem, placeMenu } from "./menu";
import { ContextMenuState } from "./menu.svelte";

interface Doc { name: string; n: number }

describe("EditState", () => {
  it("makes the draft at the first edit, and keeps it after", () => {
    const s = new EditState<Doc>((d) => d.name);
    s.say("old");
    const d = s.edit({ current: false, make: () => ({ name: "A", n: 1 }) });
    d.n = 2;
    expect(s.notice).toBeNull();
    expect(s.edit({ current: true, make: () => ({ name: "A", n: 1 }) }).n).toBe(2);
    expect(s.unsaved).toBe(true);
  });

  it("replaces a draft that isn't of what's shown", () => {
    const s = new EditState<Doc>((d) => d.name);
    s.edit({ current: false, make: () => ({ name: "A", n: 1 }) });
    expect(s.edit({ current: false, make: () => ({ name: "B", n: 5 }) }).name).toBe("B");
  });

  it("drops the draft on picking another, and says so", () => {
    const s = new EditState<Doc>((d) => d.name);
    s.edit({ current: false, make: () => ({ name: "A", n: 1 }) });
    s.ask({ op: "add", ask: "?", value: "", subject: "A" });
    s.pick("B", "water");
    expect(s.draft).toBeNull();
    expect(s.naming).toBeNull();
    expect([s.picked, s.view]).toEqual(["B", "water"]);
    expect(s.notice).toEqual({ text: "discarded the changes to A" });
    s.pick("C");
    expect(s.notice).toBeNull();
    expect(s.view).toBe("water");
    expect(s.unsaved).toBe(false);
  });

  it("is unsaved while a name is asked", () => {
    const s = new EditState<Doc>((d) => d.name);
    s.ask({ op: "rename", ask: "?", value: "A", subject: "A" });
    expect(s.unsaved).toBe(true);
  });
});

describe("the menu", () => {
  it("opens on the menu key or Shift+F10", () => {
    expect(isMenuKey({ key: "ContextMenu", shiftKey: false })).toBe(true);
    expect(isMenuKey({ key: "F10", shiftKey: true })).toBe(true);
    expect(isMenuKey({ key: "F10", shiftKey: false })).toBe(false);
    expect(menuAt({ left: 100, bottom: 40 })).toEqual({ x: 112, y: 42 });
  });

  it("stays inside the window", () => {
    const at = { width: 200, height: 100, viewWidth: 800, viewHeight: 600 };
    expect(placeMenu({ ...at, x: 750, y: 580 })).toEqual({ left: 592, top: 492 });
    expect(placeMenu({ ...at, x: -10, y: 2 })).toEqual({ left: 4, top: 4 });
  });

  it("moves round its ends with the arrows", () => {
    expect(nextItem({ key: "ArrowDown", i: 2, n: 3 })).toBe(0);
    expect(nextItem({ key: "ArrowUp", i: 0, n: 3 })).toBe(2);
    expect(nextItem({ key: "ArrowUp", i: -1, n: 3 })).toBe(1);
    expect(nextItem({ key: "Tab", i: 0, n: 3 })).toBeNull();
  });

  it("asks twice before a danger item runs", () => {
    const m = new ContextMenuState();
    const ran: string[] = [];
    m.open({ x: 0, y: 0, items: [{ label: "Delete", danger: true, confirm: "Click again", run: () => ran.push("del") }] });
    m.choose(0);
    expect(m.confirming).toBe(0);
    expect(ran).toEqual([]);
    m.choose(0);
    expect(ran).toEqual(["del"]);
    expect(m.shown).toBeNull();
  });

  it("isn't opened with nothing in it", () => {
    const m = new ContextMenuState();
    m.open({ x: 0, y: 0, items: [] });
    expect(m.shown).toBeNull();
  });
});
