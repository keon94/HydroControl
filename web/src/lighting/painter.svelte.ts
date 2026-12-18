// SPDX-License-Identifier: MIT
/**
 * The per-key editor's canvas: each key's colour, the keys selected, and
 * the colour being painted. Nothing is sent from here; the keyboard can't be
 * read back, so this is the only record of what was painted.
 */
import type { KeyClick, KeyRegion } from "../lib/models";
import { clicked, defaultColors, KEYS, paintAll, paintKeys, regionKeys } from "./keys";

export class KeyPainter {
  colors = $state.raw<Readonly<Record<string, string>>>(defaultColors(KEYS));
  selection = $state.raw<readonly string[]>([]);
  paint = $state("#37D6D6");

  /** Selects by a click on key `id`. */
  click(id: string, how: KeyClick): void {
    this.selection = clicked({ keys: KEYS, selection: this.selection, id, how });
  }

  /** Selects every key of `region`, or every key. */
  selectRegion(region: KeyRegion | "all"): void {
    this.selection = regionKeys(KEYS, region);
  }

  clear(): void {
    this.selection = [];
  }

  /** Picks the paint, and colours the selected keys with it. */
  pick(hex: string): void {
    this.paint = hex;
    this.colors = paintKeys(this.colors, { ids: this.selection, hex });
  }

  /** Every key in the paint. */
  fillAll(): void {
    this.colors = paintAll(KEYS, this.paint);
  }

  /** Every key in `hex`: what the keyboard now shows after a one-colour write. */
  setAll(hex: string): void {
    this.colors = paintAll(KEYS, hex);
  }
}
