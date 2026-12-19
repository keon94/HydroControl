// SPDX-License-Identifier: MIT
import { describe, expect, it } from "vitest";
import { canPin, checkAddress } from "./address";

describe("checkAddress", () => {
  it("takes a whole address, upper-cased and trimmed", () => {
    expect(checkAddress(" eb:e8:ba:43:ba:17 ")).toEqual({
      state: "ok", say: "A Bluetooth address: Pin to use it.", value: "EB:E8:BA:43:BA:17",
    });
  });

  it("says when it's the address pinned now", () => {
    expect(checkAddress("eb:e8:ba:43:ba:17", "EB:E8:BA:43:BA:17").say).toBe("Pinned now.");
  });

  it("calls nothing typed not pinned", () => {
    expect(checkAddress("  ").state).toBe("empty");
  });

  it("counts the pairs of an address still being typed", () => {
    expect(checkAddress("EB:E8:B")).toMatchObject({ state: "partial", say: "2 of 6 pairs" });
    expect(checkAddress("EB:E8:")).toMatchObject({ state: "partial", say: "2 of 6 pairs" });
    expect(checkAddress("EB:E8:BA:43:BA:1")).toMatchObject({ state: "partial", say: "5 of 6 pairs" });
  });

  it("names a character that isn't a hex digit, and where", () => {
    expect(checkAddress("EB:G8")).toMatchObject({ state: "bad", say: "“G” isn't a hex digit (0–9, A–F): pair 2" });
    expect(checkAddress("eb:e8:bx").say).toBe("“X” isn't a hex digit (0–9, A–F): pair 3");
    expect(checkAddress("EB-E8").state).toBe("bad");
  });

  it("refuses a pair of the wrong length once it's closed", () => {
    expect(checkAddress("EBE")).toMatchObject({ state: "bad", say: "pair 1 has 3 digits: two between colons" });
    expect(checkAddress("E:E8")).toMatchObject({ state: "bad", say: "pair 1 has one digit: two between colons" });
    expect(checkAddress(":E8")).toMatchObject({ state: "bad", say: "pair 1 has none: two between colons" });
  });

  it("refuses more than six pairs", () => {
    expect(checkAddress("EB:E8:BA:43:BA:17:")).toMatchObject({ state: "bad", say: "7 pairs: an address has six" });
  });
});

describe("canPin", () => {
  it("pins a whole address that isn't the one pinned", () => {
    expect(canPin(checkAddress("EB:E8:BA:43:BA:17"), null)).toBe(true);
    expect(canPin(checkAddress("eb:e8:ba:43:ba:17"), "EB:E8:BA:43:BA:17")).toBe(false);
    expect(canPin(checkAddress("EB:E8"), null)).toBe(false);
  });
});
