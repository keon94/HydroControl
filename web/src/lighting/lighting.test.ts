// SPDX-License-Identifier: MIT
import { describe, expect, it } from "vitest";
import type { Dock } from "$client";
import { hexToRgb, inkOn, luminance, parseHex, rgbToHex, withChannel } from "./color";
import {
  buildKeys, clicked, clickOf, defaultColors, KEYS, labelSize, paintKeys, regionKeys, regionOf, selectionText, shortcutOf,
} from "./keys";
import {
  appliedText, lightbarFromProfile, lightbarTakes, dockLightChoices, dockLightColor, dockLightOffered, dockLightShown,
  effectChoices, effectColorName, effectTakes, keyboardTab, lightMissing, lightTag, shownEffect, wireSpeed,
} from "./lighting";

const key = (id: string): (typeof KEYS)[number] => {
  const k = KEYS.find((x) => x.id === id);
  if (!k) throw new Error(`no key ${id}`);
  return k;
};

describe("the keyboard's drawing", () => {
  it("has the function row and five rows: 6 × 21 keys and the numpad, each id once", () => {
    const ids = KEYS.map((k) => k.id);
    expect(new Set(ids).size).toBe(ids.length);
    expect(KEYS.filter((k) => k.region === "frow")).toHaveLength(20);
    expect(KEYS.filter((k) => k.region === "numpad")).toHaveLength(17);
    expect(buildKeys()).toEqual(KEYS);
  });

  it("uses the ids the daemon maps to the matrix", () => {
    expect(key("f0").label).toBe("Esc");
    expect(key("m0_13").label).toBe("Bksp");
    expect(key("m1_2").label).toBe("W");
    expect(key("p1_3").label).toBe("+");
  });

  it("lays the main block out in quarter units, the numpad from column 61", () => {
    expect(key("m0_0").grid).toEqual({ column: "1 / span 4", row: "1 / span 2" });
    expect(key("m0_13").grid).toEqual({ column: "53 / span 8", row: "1 / span 2" });
    expect(key("m1_0").grid).toEqual({ column: "1 / span 6", row: "3 / span 2" });
    expect(key("p0_0").grid).toEqual({ column: "61 / span 4", row: "1 / span 2" });
    expect(key("f0").grid).toBeNull();
  });

  it("fills every row of the main block to column 60", () => {
    for (let row = 0; row < 5; row++) {
      const main = KEYS.filter((k) => k.row === row && k.id.startsWith("m"));
      const ends = main.map((k) => {
        const [start, span] = (k.grid?.column ?? "").split(" / span ").map(Number);
        return (start ?? 0) + (span ?? 0) - 1;
      });
      expect(Math.max(...ends)).toBe(60);
    }
  });

  it("stacks ↓ under ↑, in the same columns, half a row each", () => {
    expect(key("m4_8").label).toBe("↑");
    expect(key("m4_8").grid).toEqual({ column: "53 / span 4", row: "9 / span 1" });
    expect(key("m4_9").grid).toEqual({ column: "53 / span 4", row: "10 / span 1" });
    expect(key("m4_10").grid).toEqual({ column: "57 / span 4", row: "9 / span 2" });
  });

  it("spans Num+ and NumEnter over two rows", () => {
    expect(key("p1_3").grid?.row).toBe("3 / span 4");
    expect(key("p3_3").grid?.row).toBe("7 / span 4");
  });

  it("puts keys in their regions: WASD only on its own rows", () => {
    expect(regionOf("W", 1)).toBe("wasd");
    expect(regionOf("S", 2)).toBe("wasd");
    expect(regionOf("D", 0)).toBe("main");
    expect(regionOf("↑", 4)).toBe("arrows");
    expect(regionOf("Shift", 3)).toBe("mods");
    expect(regionKeys(KEYS, "wasd").map((id) => key(id).label)).toEqual(["W", "A", "S", "D"]);
    expect(regionKeys(KEYS, "all")).toHaveLength(KEYS.length);
  });

  it("starts WASD yellow and the rest the accent", () => {
    const colors = defaultColors(KEYS);
    expect(colors["m1_2"]).toBe("#FFE000");
    expect(colors["m1_1"]).toBe("#8CBF73");
  });
});

describe("selecting keys", () => {
  it("reads a click: alt for the row, shift to add, else just the key", () => {
    expect(clickOf({ altKey: true, shiftKey: true })).toBe("row");
    expect(clickOf({ altKey: false, shiftKey: true })).toBe("toggle");
    expect(clickOf({ altKey: false, shiftKey: false })).toBe("only");
  });

  it("selects one key, adds and takes out with shift", () => {
    expect(clicked({ keys: KEYS, selection: ["f0", "f1"], id: "f2", how: "only" })).toEqual(["f2"]);
    expect(clicked({ keys: KEYS, selection: ["f0"], id: "f2", how: "toggle" })).toEqual(["f0", "f2"]);
    expect(clicked({ keys: KEYS, selection: ["f0", "f2"], id: "f0", how: "toggle" })).toEqual(["f2"]);
  });

  it("selects a whole row with alt: the function row, or a row with its numpad keys", () => {
    expect(clicked({ keys: KEYS, selection: [], id: "f4", how: "row" })).toHaveLength(20);
    const row = clicked({ keys: KEYS, selection: [], id: "m0_3", how: "row" });
    expect(row).toContain("m0_13");
    expect(row).toContain("p0_3");
    expect(row).not.toContain("f0");
    expect(row).not.toContain("m1_0");
  });

  it("paints only the keys selected", () => {
    const painted = paintKeys({ a: "#000000", b: "#000000" }, { ids: ["b"], hex: "#FF0000" });
    expect(painted).toEqual({ a: "#000000", b: "#FF0000" });
  });

  it("says what's selected", () => {
    expect(selectionText(0)).toBe("no selection");
    expect(selectionText(1)).toBe("1 key selected");
    expect(selectionText(12)).toBe("12 keys selected");
  });

  it("takes Escape and Ctrl+A, but leaves Ctrl+A to a field being typed in", () => {
    expect(shortcutOf({ key: "Escape", ctrlKey: false, metaKey: false, typing: false })).toBe("clear");
    expect(shortcutOf({ key: "a", ctrlKey: true, metaKey: false, typing: false })).toBe("all");
    expect(shortcutOf({ key: "A", ctrlKey: false, metaKey: true, typing: false })).toBe("all");
    expect(shortcutOf({ key: "a", ctrlKey: true, metaKey: false, typing: true })).toBeNull();
    expect(shortcutOf({ key: "a", ctrlKey: false, metaKey: false, typing: false })).toBeNull();
  });

  it("sizes a label by its length", () => {
    expect(labelSize("Q")).toBe(9.5);
    expect(labelSize("F10")).toBe(8.5);
    expect(labelSize("ScrnCap")).toBe(7.5);
  });
});

describe("colours", () => {
  it("goes between hex and bytes, rounded and kept to 0-255", () => {
    expect(hexToRgb("#37D6D6")).toEqual([0x37, 0xd6, 0xd6]);
    expect(hexToRgb("zz")).toEqual([0, 0, 0]);
    expect(rgbToHex([255, 128.4, 0])).toBe("#FF8000");
    expect(rgbToHex([300, -5, 15])).toBe("#FF000F");
    expect(rgbToHex(hexToRgb("#8cbf73"))).toBe("#8CBF73");
  });

  it("sets one channel", () => {
    expect(withChannel([1, 2, 3], { index: 1, value: 200 })).toEqual([1, 200, 3]);
  });

  it("takes a typed hex only once it's six digits, with or without #", () => {
    expect(parseHex("#ff00aa")).toBe("#FF00AA");
    expect(parseHex(" 00ff00 ")).toBe("#00FF00");
    expect(parseHex("#ff00a")).toBeNull();
    expect(parseHex("#gg0000")).toBeNull();
  });

  it("writes dark on a light key and light on a dark one", () => {
    expect(luminance("#FFFFFF")).toBeCloseTo(1);
    expect(luminance("#000000")).toBe(0);
    expect(inkOn("#FFE000")).toBe("rgba(0,0,0,.78)");
    expect(inkOn("#3E7BFA")).toBe("rgba(255,255,255,.92)");
  });
});

describe("the keyboard's effects", () => {
  const params = { breathing: ["speed", "brightness", "color", "save"], rainbow: ["brightness", "save"] };

  it("are the daemon's, in its order", () => {
    expect(effectChoices(params)).toEqual([{ id: "breathing", name: "Breathing" }, { id: "rainbow", name: "Rainbow" }]);
    expect(effectChoices(null)).toEqual([]);
  });

  it("keep the one picked if the keyboard has it, else its first", () => {
    expect(shownEffect({ params, picked: "rainbow" })).toBe("rainbow");
    expect(shownEffect({ params, picked: "ripple" })).toBe("breathing");
    expect(shownEffect({ params: null, picked: "rainbow" })).toBe("rainbow");
  });

  it("are offered only the settings they take", () => {
    expect(effectTakes(params, { effect: "breathing", setting: "speed" })).toBe(true);
    expect(effectTakes(params, { effect: "rainbow", setting: "speed" })).toBe(false);
    expect(effectTakes(params, { effect: "rainbow", setting: "color" })).toBe(false);
    expect(effectTakes(null, { effect: "breathing", setting: "color" })).toBe(false);
  });

  it("name the firmware's colour slots as it does: 0 is none, 8 random", () => {
    expect(effectColorName(0)).toBe("None");
    expect(effectColorName(5)).toBe("Blue");
    expect(effectColorName(6)).toBe("Teal");
    expect(effectColorName(8)).toBe("Random");
    expect(effectColorName(9)).toBe("?");
  });
});

describe("speed on the wire", () => {
  it("runs backwards, and reads back the same way", () => {
    expect(wireSpeed(10)).toBe(1);
    expect(wireSpeed(1)).toBe(10);
    expect(wireSpeed(wireSpeed(3))).toBe(3);
  });
});

describe("the keyboard's views", () => {
  it("are named by the tabs, the effects' for anything else", () => {
    expect(keyboardTab("perkey")).toBe("perkey");
    expect(keyboardTab("nope")).toBe("effect");
  });

  it("say how many keys took, in what, and whether the keyboard kept it", () => {
    expect(appliedText({ keys: 126 })).toBe("applied 126 keys");
    expect(appliedText({ keys: 126, saved: true })).toBe("applied 126 keys · saved to flash");
    expect(appliedText({ keys: 126, saved: false, color: "#37D6D6" })).toBe("applied #37D6D6 to 126 keys");
  });
});

describe("the lightbar", () => {
  it("is the profile's until changed, its speed read back from the wire", () => {
    expect(lightbarFromProfile({ lightbar_mode: "wave", lightbar_color: "#112233", lightbar_brightness: 40, lightbar_speed: 3 }))
      .toEqual({ mode: "wave", color: "#112233", brightness: 40, speed: 8 });
    expect(lightbarFromProfile(null)).toEqual({ mode: "static", color: "#8CBF73", brightness: 100, speed: 5 });
  });

  it("offers speed only where the mode animates, and colour only where it uses one", () => {
    expect(lightbarTakes("static")).toEqual({ speed: false, color: true });
    expect(lightbarTakes("breathing")).toEqual({ speed: true, color: true });
    expect(lightbarTakes("wave")).toEqual({ speed: true, color: false });
    expect(lightbarTakes("catchup")).toEqual({ speed: true, color: false });
  });
});

describe("the lights' tags", () => {
  const status = { keyboard: true, keyboard_error: "ite8291r3-ctl 0.4", lightbar: false, lightbar_error: "no bar in config/" };

  it("say what drives a light, or that it isn't there and why", () => {
    expect(lightTag(status, "keyboard")).toBe("ite8291r3-ctl 0.4");
    expect(lightMissing(status, "keyboard")).toBeNull();
    expect(lightTag(status, "lightbar")).toBe("not found");
    expect(lightMissing(status, "lightbar")).toBe("no bar in config/");
    expect(lightTag({ ...status, lightbar: true, lightbar_error: "" }, "lightbar")).toBeNull();
    expect(lightTag(null, "keyboard")).toBeNull();
  });
});

describe("the dock's light", () => {
  const dock: Dock = {
    ok: true, running: true, present: true,
    light_effects: [{ name: "breath", label: "Breathing", own_colors: false }, { name: "rainbow", label: "Rainbow", own_colors: true }],
    light_default: { effect: "system", color: "#123456" },
  };

  it("is offered while the service runs and the light has effects", () => {
    expect(dockLightOffered(dock)).toBe(true);
    expect(dockLightOffered({ ...dock, running: false })).toBe(false);
    expect(dockLightOffered({ ...dock, light_effects: [] })).toBe(false);
    expect(dockLightOffered(null)).toBe(false);
  });

  it("offers the system's, the dock's effects and off", () => {
    expect(dockLightChoices(dock).map((c) => c.id)).toEqual(["system", "breath", "rainbow", "off"]);
    expect(dockLightChoices(dock)[1]?.name).toBe("Breathing");
  });

  it("shows the edit, else the kept light, its colour falling back to the dock's then a default", () => {
    expect(dockLightShown(dock, null)).toEqual({ effect: "system", color: "#123456" });
    expect(dockLightShown({ ...dock, light: { effect: "breath", color: "#ABCDEF" } }, null))
      .toEqual({ effect: "breath", color: "#ABCDEF" });
    expect(dockLightShown({ ...dock, light_default: null }, null)).toEqual({ effect: "system", color: "#00B8FF" });
    expect(dockLightShown(dock, { effect: "off", color: "#000000" })).toEqual({ effect: "off", color: "#000000" });
  });

  it("asks for a colour only for an effect that uses one", () => {
    expect(dockLightColor(dock, "system")).toBe("system");
    expect(dockLightColor(dock, "off")).toBe("off");
    expect(dockLightColor(dock, "rainbow")).toBe("own");
    expect(dockLightColor(dock, "breath")).toBe("pick");
  });
});
