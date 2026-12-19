// SPDX-License-Identifier: MIT
/**
 * The log pane's reckoning, apart from how it is drawn: lines kept as they
 * arrive, what a search matches and marks, what the status line says, and
 * how wide the pane may be. The stream itself (its framing, `id:` and
 * `data:`, the keepalives) is read by the generated client.
 */
import type { LogEvent } from "$client";
import { LOG_MAIN_MIN, LOG_MAX, LOG_W_MIN, LOG_W_STEP } from "../lib/consts";
import type { LogLine } from "../lib/models";

/** How near the end, in px, still counts as at it. */
const AT_END_PX = 24;

/** What the pane holds after a batch, and where its numbering and run stand. */
export interface Appended {
  readonly lines: readonly LogLine[];
  readonly added: readonly LogLine[];
  readonly run: string;
  readonly k: number;
}

/**
 * `lines` with `batch` added, each numbered after `k`, and a mark where the
 * run changed (the server restarted while the pane was open); the oldest
 * dropped past LOG_MAX.
 */
export function appendLines(args: { lines: readonly LogLine[]; batch: readonly LogEvent[]; run: string; k: number }):
  Appended {
  let { run, k } = args;
  const added: LogLine[] = [];
  for (const event of args.batch) {
    if (run && event.run !== run) added.push({ k: ++k, marker: true, msg: "— the server restarted —" });
    run = event.run;
    added.push({ ...event, k: ++k });
  }
  const lines = [...args.lines, ...added];
  return { lines: lines.slice(Math.max(0, lines.length - LOG_MAX)), added, run, k };
}

/** Whether `line` shows under search `query`; a restart's mark shows only with none. */
export function matchesLine(line: LogLine, query: string): boolean {
  if (!query) return true;
  if (line.marker) return false;
  return `${line.level} ${line.name} ${line.msg}`.toLowerCase().includes(query.toLowerCase());
}

/** A piece of a line's text; `hit` where it is what was searched for. */
export interface Piece {
  readonly text: string;
  readonly hit: boolean;
}

/** `text` cut where `query` occurs (any case), each occurrence a hit. */
export function highlight(text: string, query: string): Piece[] {
  if (!query) return [{ text, hit: false }];
  const lower = text.toLowerCase();
  const q = query.toLowerCase();
  const pieces: Piece[] = [];
  let at = 0;
  for (let i = lower.indexOf(q); i >= 0; i = lower.indexOf(q, at)) {
    if (i > at) pieces.push({ text: text.slice(at, i), hit: false });
    pieces.push({ text: text.slice(i, i + q.length), hit: true });
    at = i + q.length;
  }
  if (at < text.length) pieces.push({ text: text.slice(at), hit: false });
  return pieces;
}

/** A line's time, its level when it isn't INFO, and its logger without the package's prefix. */
export function lineParts(event: LogEvent): { time: string; level: string; name: string } {
  return {
    time: new Date(event.t * 1000).toLocaleTimeString([], { hour12: false }),
    level: event.level === "INFO" ? "" : event.level,
    name: event.name.replace(/^openchassis\./, ""),
  };
}

/** The status line: how many lines (or how many match), then the connection's state. */
export function countText(args: { lines: readonly LogLine[]; query: string; status: string }): string {
  const n = args.lines.filter((l) => !l.marker).length;
  const shown = args.query
    ? `${String(args.lines.filter((l) => matchesLine(l, args.query)).length)} of ${String(n)} lines match`
    : `${String(n)} lines`;
  return args.status ? `${shown} · ${args.status}` : shown;
}

/** Whether a box scrolled so is at its end, near enough. */
export function atEnd(box: { scrollHeight: number; scrollTop: number; clientHeight: number }): boolean {
  return box.scrollHeight - box.scrollTop - box.clientHeight < AT_END_PX;
}

/**
 * The pane's width for `width` asked: at least LOG_W_MIN, and never so wide
 * that the content beside it (in a `viewport` that wide, less the sidebar's
 * `side`) gets less than LOG_MAIN_MIN.
 */
export function clampLogWidth(args: { width: number; viewport: number; side: number }): number {
  const max = args.viewport - args.side - LOG_MAIN_MIN;
  return Math.round(Math.max(LOG_W_MIN, Math.min(args.width, max)));
}

/** How far a key moves the pane's edge: left widens, right narrows; null for any other. */
export function widthStep(key: string): number | null {
  if (key === "ArrowLeft") return LOG_W_STEP;
  if (key === "ArrowRight") return -LOG_W_STEP;
  return null;
}
