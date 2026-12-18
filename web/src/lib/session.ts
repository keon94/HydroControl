// SPDX-License-Identifier: MIT
/**
 * What the window hands the page when it opens it (desktop/window.py).
 *
 * The daemon refuses a change without its token. The window passes it in the
 * URL fragment, which the browser never sends anywhere; it is kept for reloads
 * in this tab and cleared from the address bar. `lite` arrives the same way:
 * the window draws on the CPU, so the page drops its motion.
 */
import { STORAGE } from "./consts";
import type { Session } from "./models";

const HEX = /^[0-9a-f]+$/;

/** Reads the session from the fragment or, after a reload, from the tab's storage. */
export function readSession(): Session {
  try {
    const fragment = new URLSearchParams(location.hash.slice(1));
    if (fragment.has("lite")) sessionStorage.setItem(STORAGE.lite, "1");
    const token = fragment.get("t");
    if (location.hash) history.replaceState(null, "", location.pathname + location.search);
    if (token && HEX.test(token)) sessionStorage.setItem(STORAGE.token, token);
    return {
      token: sessionStorage.getItem(STORAGE.token) ?? "",
      lite: sessionStorage.getItem(STORAGE.lite) !== null,
    };
  } catch {
    // Storage can be blocked; the page still reads, it just can't change anything.
    return { token: "", lite: false };
  }
}
