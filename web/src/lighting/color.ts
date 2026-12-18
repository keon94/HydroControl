// SPDX-License-Identifier: MIT
/**
 * Colours as the lights take them: "#RRGGBB" and its three bytes.
 *
 * LEDs are additive emitters: the hardware takes an RGB triple and nothing
 * else. (CMYK is a subtractive model for ink on paper -- there is no K
 * channel to send and no white substrate to subtract from, so it would only
 * be a lossy detour back to these same three bytes.)
 */

export type Rgb = readonly [number, number, number];

/** The picker's channels, in the order of an Rgb. */
export const CHANNELS: readonly { readonly id: "r" | "g" | "b"; readonly name: string }[] = [
  { id: "r", name: "R" },
  { id: "g", name: "G" },
  { id: "b", name: "B" },
];

/** "#RRGGBB" as its three bytes; a part that isn't hex reads 0. */
export function hexToRgb(hex: string): Rgb {
  const h = hex.replace("#", "");
  const byte = (at: number): number => parseInt(h.slice(at, at + 2), 16) || 0;
  return [byte(0), byte(2), byte(4)];
}

/** Three bytes as "#RRGGBB", each rounded and kept to 0-255. */
export function rgbToHex(rgb: Rgb): string {
  const part = (v: number): string => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, "0");
  return `#${rgb.map(part).join("")}`.toUpperCase();
}

/** `rgb` with one channel (0 R, 1 G, 2 B) set to `value`. */
export function withChannel(rgb: Rgb, change: { index: number; value: number }): Rgb {
  const out: [number, number, number] = [...rgb];
  out[change.index] = change.value;
  return out;
}

/** What was typed in the hex field, as "#RRGGBB"; null while it isn't six hex digits yet. */
export function parseHex(text: string): string | null {
  const t = text.trim().replace(/^#/, "");
  return /^[0-9a-fA-F]{6}$/.test(t) ? `#${t.toUpperCase()}` : null;
}

/** How light a colour looks, 0-1 (Rec. 709 weights). */
export function luminance(hex: string): number {
  const [r, g, b] = hexToRgb(hex);
  return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
}

/** The ink that reads on a key of colour `hex`: dark on a light key, light on a dark one. */
export function inkOn(hex: string): string {
  return luminance(hex) > 0.55 ? "rgba(0,0,0,.78)" : "rgba(255,255,255,.92)";
}
