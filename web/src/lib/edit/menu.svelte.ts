// SPDX-License-Identifier: MIT
/**
 * A right-click menu's state: where it's open and with what, and which
 * item is waiting for its second click. `ContextMenu.svelte` draws it; the
 * page opens it from a right-click or the keyboard (`openFrom`).
 */
import type { MenuItem, MenuOpen } from "../models";
import { isMenuKey, menuAt } from "./menu";

export class ContextMenuState {
  shown = $state.raw<MenuOpen | null>(null);
  /** The item turned to its `confirm` text by a first click. */
  confirming = $state<number | null>(null);

  /** Opens the menu at (`x`, `y`); a menu of nothing isn't opened. */
  open(at: MenuOpen): void {
    this.confirming = null;
    this.shown = at.items.length ? at : null;
  }

  /**
   * Opens `items()` for a right-click (at the pointer) or the menu key on a
   * focused element (under it); returns whether it was one of those.
   */
  openFrom(e: MouseEvent | KeyboardEvent, items: () => readonly MenuItem[]): boolean {
    if (e instanceof KeyboardEvent) {
      if (!isMenuKey(e)) return false;
      const el = e.currentTarget as Element;
      e.preventDefault();
      this.open({ ...menuAt(el.getBoundingClientRect()), items: items() });
      return true;
    }
    e.preventDefault();
    this.open({ x: e.clientX, y: e.clientY, items: items() });
    return true;
  }

  /** Runs item `i`, once it's sure: one with `confirm` takes a second click. */
  choose(i: number): void {
    const item = this.shown?.items[i];
    if (!item) return;
    if (item.confirm && this.confirming !== i) {
      this.confirming = i;
      return;
    }
    this.close();
    item.run();
  }

  close(): void {
    this.shown = null;
    this.confirming = null;
  }
}
