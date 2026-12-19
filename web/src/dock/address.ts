// SPDX-License-Identifier: MIT
/**
 * The dock's Bluetooth address as the owner types it: six pairs of hex
 * digits joined by colons (EB:E8:BA:43:BA:17), the syntax the daemon takes.
 * Checked as it's typed, so a mistake is named where it is, and a whole
 * address can be pinned.
 */
import type { AddressCheck } from "../lib/models";

const PAIRS = 6;
const NOT_HEX = /[^0-9A-Fa-f]/u;

/** What's wrong with one pair, or null; `last` may still be being typed. */
function pairFault(pair: string, at: { n: number; last: boolean }): string | null {
  const bad = NOT_HEX.exec(pair)?.[0];
  if (bad !== undefined) return `“${bad.toUpperCase()}” isn't a hex digit (0–9, A–F): pair ${String(at.n)}`;
  if (pair.length > 2) return `pair ${String(at.n)} has ${String(pair.length)} digits: two between colons`;
  if (!at.last && pair.length < 2) return `pair ${String(at.n)} has ${pair.length ? "one digit" : "none"}: two between colons`;
  return null;
}

/**
 * `text` checked as a Bluetooth address, surrounding spaces ignored; said
 * so when it's the address `pinned` now.
 */
export function checkAddress(text: string, pinned: string | null = null): AddressCheck {
  const typed = text.trim();
  if (!typed) return { state: "empty", say: "Not pinned: the dock is found by its name.", value: null };
  const pairs = typed.split(":");
  if (pairs.length > PAIRS) return { state: "bad", say: `${String(pairs.length)} pairs: an address has six`, value: null };
  for (const [i, pair] of pairs.entries()) {
    const fault = pairFault(pair, { n: i + 1, last: i === pairs.length - 1 });
    if (fault) return { state: "bad", say: fault, value: null };
  }
  const whole = pairs.length === PAIRS && pairs[PAIRS - 1]?.length === 2;
  if (!whole) {
    const done = pairs.filter((p) => p.length === 2).length;
    return { state: "partial", say: `${String(done)} of 6 pairs`, value: null };
  }
  const value = typed.toUpperCase();
  return { state: "ok", say: value === pinned ? "Pinned now." : "A Bluetooth address: Pin to use it.", value };
}

/** Whether Pin may run: a whole address, not the one already pinned. */
export function canPin(check: AddressCheck, pinned: string | null): boolean {
  return check.state === "ok" && check.value !== pinned;
}
