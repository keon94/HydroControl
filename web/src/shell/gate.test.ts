// SPDX-License-Identifier: MIT
import { describe, expect, it } from "vitest";
import { gateFailure, versionsText } from "./gate";

describe("versionsText", () => {
  it("names each part's version", () => {
    expect(versionsText({ ec: "1.07", bios: "N.1.10" }, "unreadable")).toBe("EC 1.07 and BIOS N.1.10");
  });

  it("says what couldn't be read", () => {
    expect(versionsText({ ec: null }, "unreadable")).toBe("EC unreadable");
  });
});

describe("gateFailure", () => {
  it("the token's refusal says only the app can answer", () => {
    expect(gateFailure({ error: "forbidden", token: false })).toBe("Only the HydroControl app can answer this.");
  });

  it("else the service's error, else that it didn't answer", () => {
    expect(gateFailure({ ok: false, error: "nothing to answer: the gate is open" }))
      .toBe("nothing to answer: the gate is open");
    expect(gateFailure(undefined)).toBe("The service did not answer.");
  });
});
