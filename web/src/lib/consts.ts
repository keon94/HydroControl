// SPDX-License-Identifier: MIT
/**
 * The page's fixed tables: its sections, reading styles, graphs and
 * thresholds. Data, not code -- the components are drawn from these.
 */
import type { Graph, Icon, Reading, Section, StatColor, Viz } from "./models";

export const SECTIONS: readonly Section[] = [
  { id: "overview", name: "Overview", sub: "live telemetry · 1 Hz",
    icon: { paths: ["M4.5 18a7.5 7.5 0 1 1 15 0", "M12 15.5 14.8 10"], circles: [{ cx: 12, cy: 15.5, r: 1.4 }] } },
  { id: "perf", name: "Performance", sub: "EC power limits · volatile",
    icon: { paths: ["M13 2 4.5 13.5H11L10.5 22 19 10.5h-6.5L13 2z"] } },
  { id: "batt", name: "Battery", sub: "charging policy · health",
    icon: { paths: ["M4 7h13a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2z",
      "M22 10.5v3", "M12.5 8.5 9.5 12.5h2.3l-1.1 3"] } },
  { id: "fans", name: "Fans", sub: "curve control · verified",
    icon: { paths: ["M3 8h9a3 3 0 1 0-3-3M3 12h13a3 3 0 1 1-3 3M3 16h7a3 3 0 1 1-3 3"] } },
  { id: "light", name: "Lighting", sub: "keyboard · lightbar",
    icon: { paths: ["M9.5 18h5", "M10 21h4",
      "M12 3a6 6 0 0 0-4 10.3c.6.5 1 1.3 1 2.2h6c0-.9.4-1.7 1-2.2A6 6 0 0 0 12 3z"] } },
  { id: "dock", name: "Cooling dock", sub: "Bluetooth LE", optional: true,
    icon: { paths: ["M5 13h14l-1.5 4h-11z", "M6 13V6.5A1.5 1.5 0 0 1 7.5 5h9A1.5 1.5 0 0 1 18 6.5V13",
      "M9 20.5c1-.7 2-.7 3 0s2 .7 3 0"] } },
  { id: "sys", name: "System", sub: "platform toggles · on AC and battery",
    icon: { paths: ["M4 7h16M4 12h16M4 17h16"], circles: [{ cx: 9, cy: 7, r: 1.6, filled: true },
      { cx: 15, cy: 12, r: 1.6, filled: true }, { cx: 7, cy: 17, r: 1.6, filled: true }] } },
  { id: "settings", name: "Settings", sub: "this app",
    icon: { paths: ["M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1"],
      circles: [{ cx: 12, cy: 12, r: 3 }] } },
];

export const VIZ: readonly Viz[] = [
  { id: "gauge", name: "Gauge", title: "Gauge dials",
    icon: { paths: ["M5 18a7 7 0 1 1 14 0", "M12 18 15.5 9"], circles: [{ cx: 12, cy: 18, r: 1.3 }] } },
  { id: "bars", name: "Bars", title: "Bar gauges", icon: { paths: ["M6 20V9", "M12 20V4", "M18 20v-7"] } },
  { id: "ramp", name: "Ramp", title: "Segmented ramp", icon: { paths: ["M4 16h4l2-5 3 9 2-6h5"] } },
  { id: "radial", name: "Radial", title: "Radial bars",
    icon: { paths: ["M12 3.8v2.6", "M19.7 10.4l-2.1 1.4", "M4.3 13.6l2.1-1.4"], circles: [{ cx: 12, cy: 12, r: 8.2 }] } },
];

/** Battery is not a temperature: it keeps the meter colour in every style. */
export const READINGS: readonly Reading[] = [
  { id: "cpu_temp_c", label: "CPU package", unit: "°C", max: 100, temp: true },
  { id: "gpu_temp_c", label: "GPU", unit: "°C", max: 100, temp: true },
  { id: "capacity_pct", label: "Battery", unit: "%", max: 100, temp: false },
];

export const GRAPHS: readonly Graph[] = [
  { id: "pkg", key: "package_w", name: "CPU package power", unit: "W", floor: 20 },
  { id: "cpu_mhz", key: "cpu_mhz", name: "CPU frequency", unit: "MHz", floor: 1000 },
  { id: "cpu_load", key: "cpu_load_pct", name: "CPU load", unit: "%", max: 100 },
  { id: "cpu_temp", key: "cpu_temp_c", name: "CPU temperature", unit: "°C", max: 100 },
  { id: "gpu_power", key: "gpu_power_w", name: "GPU power", unit: "W", floor: 20, gpu: true },
  { id: "gpu_core", key: "gpu_core_mhz", name: "GPU core frequency", unit: "MHz", floor: 1000, gpu: true },
  { id: "gpu_mem", key: "gpu_mem_mhz", name: "GPU memory frequency", unit: "MHz", floor: 1000, gpu: true },
  { id: "gpu_load", key: "gpu_load_pct", name: "GPU core load", unit: "%", max: 100, gpu: true },
];
export const GRAPHS_DEFAULT: readonly string[] = ["pkg", "cpu_load", "cpu_temp", "gpu_power"];

/** How many readings a graph keeps: a minute at the usual 1 Hz. */
export const HISTORY_LENGTH = 60;

/** Until the daemon says how often it reads (its monitoring intervals). */
export const SAMPLE_MS_DEFAULT = 1000;
/** How long to wait before opening the daemon's stream again once it broke. */
export const STREAM_RETRY_MS = 2000;

/** The heat thresholds, in °C: amber above the first, red above the second. */
export const TEMP_WARN_C = 78;
export const TEMP_HOT_C = 88;

/** Fan duty on the wire runs 0-255. */
export const PWM_MAX = 255;

/** Browser storage keys: the same as the old page's, so choices carry over. */
export const STORAGE = {
  token: "openchassis-token",
  lite: "openchassis-lite",
  viz: "openchassis-viz",
  graphs: "openchassis.graphs",
  stats: "openchassis-stats",
  showLogs: "openchassis-show-logs",
  logsWidth: "openchassis-logs-width",
} as const;

/** The header the daemon wants a change to carry (engine/security/apitoken.py). */
export const TOKEN_HEADER = "X-OpenChassis-Token";

/** What the machine runs on, as the daemon names it. */
export const POWER_SOURCES: Readonly<Record<string, string>> = { ac: "AC", usbc: "USB-C", battery: "Battery" };

/** How long "Applied." stays up after a write that went through. */
export const APPLIED_SHOWN_MS = 4000;

/** The lock keys the System section sets, by the daemon's names for them. */
export const LOCK_KEYS: readonly { readonly id: "num" | "caps"; readonly name: string }[] = [
  { id: "num", name: "Num Lock" },
  { id: "caps", name: "Caps Lock" },
];

/** The colours a statistics group's box can take; Plain is the pane's own. */
export const STAT_COLORS: readonly StatColor[] = [
  { id: "plain", name: "Plain" },
  { id: "grey", name: "Grey", hex: "#8b9099" }, { id: "red", name: "Red", hex: "#e5484d" },
  { id: "orange", name: "Orange", hex: "#f76b15" }, { id: "yellow", name: "Yellow", hex: "#ffc53d" },
  { id: "green", name: "Green", hex: "#46a758" }, { id: "teal", name: "Teal", hex: "#12a594" },
  { id: "blue", name: "Blue", hex: "#0090ff" }, { id: "purple", name: "Purple", hex: "#8e4ec6" },
  { id: "pink", name: "Pink", hex: "#d6409f" },
];

/** The log lines the pane keeps: what the server keeps (engine/support/logs.py). */
export const LOG_MAX = 5000;
/** How long to wait before opening the log's stream again once it broke. */
export const LOG_RETRY_MS = 2000;
/**
 * The log pane's width, dragged by its left edge: at least LOG_W_MIN, and
 * never so wide that the content gets less than LOG_MAIN_MIN. An arrow key
 * moves it by LOG_W_STEP.
 */
export const LOG_W_MIN = 260;
export const LOG_MAIN_MIN = 360;
export const LOG_W_STEP = 16;

/**
 * The curve chart's frame (lib/edit/curve.ts): a fixed viewBox, so a drag
 * maps to temperature and value however wide the card is; and its span of
 * temperatures, whole degrees.
 */
export const CHART = { width: 520, height: 210, pad: { l: 52, r: 10, t: 12, b: 24 } } as const;
export const CURVE_T_MIN = 30;
export const CURVE_T_MAX = 100;
/** The temperatures marked across a curve chart, and the values up its side. */
export const CURVE_T_TICKS: readonly number[] = [30, 40, 50, 60, 70, 80, 90, 100];
export const CURVE_Y_TICKS: readonly number[] = [0, 25, 50, 75, 100];

/**
 * How long the dock's fill routine runs, in seconds, said before it starts:
 * the daemon's status carries the length only while it runs (`priming`).
 */
export const DOCK_FILL_S_DEFAULT = 68;

/** The tooltip on a profile of the machine's or the dock's own. */
export const BUILTIN_TIP = "The machine's own: read-only. Right-click to add a profile of your own from it.";

/** The action bar's icons. */
export const ACTION_ICONS: Readonly<Record<"undo" | "save" | "apply", Icon>> = {
  undo: { paths: ["M9 14 4 9l5-5", "M4 9h10.5a5.5 5.5 0 0 1 0 11H11"] },
  save: { paths: ["M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z", "M17 21v-8H7v8", "M7 3v5h8"] },
  apply: { paths: ["M20 6 9 17l-5-5"] },
};
