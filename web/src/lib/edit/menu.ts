// SPDX-License-Identifier: MIT
/** The right-click menu's arithmetic and keys: plain functions, no page. */

/** Whether a key opens the menu on a focused item: the menu key, or Shift+F10. */
export function isMenuKey(e: { key: string; shiftKey: boolean }): boolean {
  return e.key === "ContextMenu" || (e.shiftKey && e.key === "F10");
}

/** Where the menu opens from the keyboard: under the item, a little in. */
export function menuAt(rect: { left: number; bottom: number }): { x: number; y: number } {
  return { x: rect.left + 12, y: rect.bottom + 2 };
}

/** The menu's corner, moved in so all of it is in the window, 4 px from the top and left, 8 from the far edges. */
export function placeMenu(args: {
  x: number; y: number; width: number; height: number; viewWidth: number; viewHeight: number;
}): { left: number; top: number } {
  return {
    left: Math.max(4, Math.min(args.x, args.viewWidth - args.width - 8)),
    top: Math.max(4, Math.min(args.y, args.viewHeight - args.height - 8)),
  };
}

/** The item focus moves to from `i` of `n` with the arrow keys, round the ends; null for other keys. */
export function nextItem(args: { key: string; i: number; n: number }): number | null {
  if (args.key === "ArrowDown") return (args.i + 1) % args.n;
  if (args.key === "ArrowUp") return (args.i + args.n - 1) % args.n;
  return null;
}
