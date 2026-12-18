// SPDX-License-Identifier: MIT
/**
 * The Settings section's reckoning, apart from how it is drawn: the
 * daemon's monitoring sources and what setting one says, and the statistics
 * pane's placements.
 */
import type { Interval, Monitoring, MonitoringChoice, StatInfo } from "$client";
import type { Choice } from "../lib/models";

export type MonitorSourceId = keyof Monitoring;

/** A source the daemon reads on its own interval, the service's, for every window. */
export interface MonitorSource {
  readonly id: MonitorSourceId;
  readonly name: string;
  readonly desc: string;
}

export const MONITOR_SOURCES: readonly MonitorSource[] = [
  { id: "ec", name: "EC",
    desc: "Temperatures, fans and the battery. Each read costs the EC time, so it can't go below its least." },
  { id: "kernel", name: "Kernel",
    desc: "CPU load, clock and package power, and the GPU's clocks and load. Nothing is asked of the EC." },
];

export const STATS_PLACES: readonly Choice[] = [
  { id: "top", name: "Top" },
  { id: "bottom", name: "Bottom" },
];

/** Each source with its interval now and its bounds; none until the daemon said. */
export function monitorRows(monitoring: Monitoring | null | undefined):
  { source: MonitorSource; interval: Interval }[] {
  if (!monitoring) return [];
  return MONITOR_SOURCES.map((source) => ({ source, interval: monitoring[source.id] }));
}

/** The request that reads `source` every `ms`, leaving the other as it is. */
export function monitorChoice(args: { source: MonitorSourceId; ms: number }): MonitoringChoice {
  return { [args.source]: args.ms };
}

/** What a set interval says once it went through. */
export function monitorDone(args: { source: MonitorSourceId; ms: number }): string {
  const name = MONITOR_SOURCES.find((s) => s.id === args.source)?.name ?? args.source;
  return `${name}: every ${String(args.ms)} ms`;
}

/** Whether any figure shown is read from the GPU, which reading can keep awake. */
export function readsGpu(shown: readonly StatInfo[]): boolean {
  return shown.some((s) => s.needs === "gpu");
}
