// SPDX-License-Identifier: MIT
import { describe, expect, it } from "vitest";
import type { NativeMode } from "$client";
import { modeRefusal } from "./modes";

describe("modeRefusal", () => {
  const native: NativeMode[] = [{ id: "beast", name: "beast", label: "Beast", icon: "", desc: "", refused_on: ["battery"] }];

  it("says why the firmware refuses a mode on a source", () => {
    expect(modeRefusal({ native, id: "beast", source: "battery" })).toBe(
      "Beast can't be used on battery: the firmware keeps the mode it's in");
    expect(modeRefusal({ native, id: "beast", source: "ac" })).toBe("");
    expect(modeRefusal({ native, id: "office", source: "battery" })).toBe("");
  });

  it("says nothing while the source isn't known", () => {
    expect(modeRefusal({ native, id: "beast", source: null })).toBe("");
  });
});
