// SPDX-License-Identifier: MIT
/**
 * The keyboard as the per-key editor draws it, and selecting keys on it.
 *
 * The drawing is the page's: the daemon addresses keys by these visual ids
 * and maps them to the keyboard's matrix with config/'s layout, so the ids
 * here are what it takes, and nothing on the wire says how the keys look.
 *
 * Widths are in QUARTER units. The main block is columns 1-60, the numpad
 * 61-76, over 10 half-height rows so ↑/↓ stack and Num+/NumEnter span two
 * rows.
 */
import type { KeyCap, KeyClick, KeyRegion } from "../lib/models";

/** A key on the grid: label, width, and its height in half rows (2 by default). `half`: in the lower half, under the key before it. */
type KeySpec = readonly [label: string, width: number, shape?: { readonly span?: number; readonly half?: boolean }];

interface RowSpec {
  readonly start: number;
  readonly main: readonly KeySpec[];
  readonly pad: readonly KeySpec[];
}

const FUNCTION_ROW: readonly string[] = [
  "Esc", "F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "F10", "F11", "F12",
  "ScrnCap", "PrtSc", "Del", "Home", "PgUp", "PgDn", "End",
];

const ROWS: readonly RowSpec[] = [
  { start: 1,
    main: [["`", 4], ["1", 4], ["2", 4], ["3", 4], ["4", 4], ["5", 4], ["6", 4], ["7", 4], ["8", 4], ["9", 4],
      ["0", 4], ["-", 4], ["=", 4], ["Bksp", 8]],
    pad: [["NumLk", 4], ["/", 4], ["*", 4], ["−", 4]] },
  { start: 3,
    main: [["Tab", 6], ["Q", 4], ["W", 4], ["E", 4], ["R", 4], ["T", 4], ["Y", 4], ["U", 4], ["I", 4], ["O", 4],
      ["P", 4], ["[", 4], ["]", 4], ["\\", 6]],
    pad: [["7", 4], ["8", 4], ["9", 4], ["+", 4, { span: 4 }]] },
  { start: 5,
    main: [["Caps", 7], ["A", 4], ["S", 4], ["D", 4], ["F", 4], ["G", 4], ["H", 4], ["J", 4], ["K", 4], ["L", 4],
      [";", 4], ["'", 4], ["Enter", 9]],
    pad: [["4", 4], ["5", 4], ["6", 4]] },
  { start: 7,
    main: [["Shift", 9], ["Z", 4], ["X", 4], ["C", 4], ["V", 4], ["B", 4], ["N", 4], ["M", 4], [",", 4], [".", 4],
      ["/", 4], ["Shift", 11]],
    pad: [["1", 4], ["2", 4], ["3", 4], ["↵", 4, { span: 4 }]] },
  { start: 9,
    main: [["Ctrl", 5], ["Fn", 4], ["Super", 4], ["Alt", 5], ["", 22], ["Alt", 4], ["Ctrl", 4],
      ["←", 4], ["↑", 4, { span: 1 }], ["↓", 4, { span: 1, half: true }], ["→", 4]],
    pad: [["0", 8], [".", 4]] },
];

/** Where the numpad's columns start. */
const PAD_COLUMN = 61;

const ARROWS: readonly string[] = ["←", "↑", "↓", "→"];
const MODIFIERS: readonly string[] = ["Ctrl", "Fn", "Super", "Alt", "Shift", "Caps", "Tab"];

/** The regions offered to select at once, and "all". */
export const SELECT_REGIONS: readonly (KeyRegion | "all")[] = ["all", "frow", "wasd", "arrows", "numpad", "mods"];

/** The colours keys start with, before anything is painted. */
export const KEY_DEFAULT = "#8CBF73";
export const WASD_DEFAULT = "#FFE000";

/** Which region a main-block key is in; W, A, S and D only on their own rows. */
export function regionOf(label: string, row: number): KeyRegion {
  if (["W", "A", "S", "D"].includes(label) && (row === 1 || row === 2)) return "wasd";
  if (ARROWS.includes(label)) return "arrows";
  if (MODIFIERS.includes(label)) return "mods";
  return "main";
}

/** One row's main block then numpad, placed on the grid. */
function placeRow(spec: RowSpec, row: number): KeyCap[] {
  const out: KeyCap[] = [];
  let column = 1;
  spec.main.forEach(([label, width, shape], i) => {
    // A half key sits under the one before it, in the same columns.
    const half = shape?.half ?? false;
    const at = half ? column - width : column;
    const top = half ? spec.start + 1 : spec.start;
    out.push({ id: `m${String(row)}_${String(i)}`, label, region: regionOf(label, row), row,
      grid: { column: `${String(at)} / span ${String(width)}`, row: `${String(top)} / span ${String(shape?.span ?? 2)}` } });
    if (!half) column += width;
  });
  let pad = PAD_COLUMN;
  spec.pad.forEach(([label, width, shape], i) => {
    out.push({ id: `p${String(row)}_${String(i)}`, label, region: "numpad", row,
      grid: { column: `${String(pad)} / span ${String(width)}`, row: `${String(spec.start)} / span ${String(shape?.span ?? 2)}` } });
    pad += width;
  });
  return out;
}

/** Every key: the function row first, then the grid's rows, number row first. */
export function buildKeys(): readonly KeyCap[] {
  const top: KeyCap[] = FUNCTION_ROW.map((label, i) => ({ id: `f${String(i)}`, label, region: "frow", row: null, grid: null }));
  return [...top, ...ROWS.flatMap((spec, row) => placeRow(spec, row))];
}

export const KEYS: readonly KeyCap[] = buildKeys();

/** The colours every key starts with: WASD yellow, the rest the accent. */
export function defaultColors(keys: readonly KeyCap[]): Readonly<Record<string, string>> {
  return Object.fromEntries(keys.map((k) => [k.id, k.region === "wasd" ? WASD_DEFAULT : KEY_DEFAULT]));
}

/** Every key in one colour. */
export function paintAll(keys: readonly KeyCap[], hex: string): Readonly<Record<string, string>> {
  return Object.fromEntries(keys.map((k) => [k.id, hex]));
}

/** `colors` with each of `ids` in `hex`. */
export function paintKeys(colors: Readonly<Record<string, string>>, paint: { ids: readonly string[]; hex: string }): Readonly<Record<string, string>> {
  return { ...colors, ...Object.fromEntries(paint.ids.map((id) => [id, paint.hex])) };
}

/** How a click picks: alt for the row, shift to add or take out, else just the key. */
export function clickOf(e: { readonly altKey: boolean; readonly shiftKey: boolean }): KeyClick {
  if (e.altKey) return "row";
  return e.shiftKey ? "toggle" : "only";
}

/** The selection after a click on key `id`. */
export function clicked(args: { keys: readonly KeyCap[]; selection: readonly string[]; id: string; how: KeyClick }): string[] {
  const { keys, selection, id, how } = args;
  if (how === "only") return [id];
  if (how === "toggle") return selection.includes(id) ? selection.filter((s) => s !== id) : [...selection, id];
  const key = keys.find((k) => k.id === id);
  if (!key) return [...selection];
  return keys.filter((k) => k.row === key.row).map((k) => k.id);
}

/** Every key of `region`, or every key. */
export function regionKeys(keys: readonly KeyCap[], region: KeyRegion | "all"): string[] {
  return keys.filter((k) => region === "all" || k.region === region).map((k) => k.id);
}

/** What's selected, in words. */
export function selectionText(count: number): string {
  if (!count) return "no selection";
  return `${String(count)} key${count === 1 ? "" : "s"} selected`;
}

/** A label's size on its key, in px: the longer, the smaller. */
export function labelSize(label: string): number {
  if (label.length > 4) return 7.5;
  return label.length > 2 ? 8.5 : 9.5;
}

/**
 * What a key press does in the editor: Escape clears, Ctrl+A (or ⌘A) selects
 * every key. Not while typing in a field, which keeps its own.
 */
export function shortcutOf(e: { readonly key: string; readonly ctrlKey: boolean; readonly metaKey: boolean; readonly typing: boolean }): "clear" | "all" | null {
  if (e.key === "Escape") return "clear";
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "a" && !e.typing) return "all";
  return null;
}
