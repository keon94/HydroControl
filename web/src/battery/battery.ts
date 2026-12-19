// SPDX-License-Identifier: MIT
/**
 * The Battery section's reckoning, apart from how it is drawn: what each
 * Power Saver and lighting choice does, where the cells' voltage sits on
 * its bar, and what the live figures say in words.
 */
import type { ChargeMode, Rtx, Telemetry } from "$client";
import type { Choice } from "../lib/models";

/** A choice with the line that says what it does. */
export interface Described extends Choice {
  readonly desc: string;
}

/** Power Saver's modes (engine/battery/powersaver.py). */
export const SAVER_MODES: readonly Described[] = [
  { id: "auto", name: "Auto", desc: "On when you unplug, off when you plug in." },
  { id: "on", name: "On", desc: "Always on, plugged in or not." },
  { id: "off", name: "Off", desc: "Never on." },
];

/** The keyboard and chin bar while unplugged; the server gives them back on AC. */
export const LIGHTING_MODES: readonly Described[] = [
  { id: "keep", name: "Keep", desc: "Lighting is not touched on battery." },
  { id: "dim", name: "Dim", desc: "Keyboard to 10 / 50 at most, chin bar to 20%. Restored on AC." },
  { id: "off", name: "Off", desc: "Keyboard and chin bar off on battery. Restored on AC." },
];

/**
 * The volts-per-cell bar: 3.00 V is a conventional Li-ion cutoff and 4.450
 * the pack's rating, so the track spans what the cells could do; the
 * firmware stops charging at the ceiling. One machine's pack, as measured.
 */
export const VOLTS = { min: 3.0, ceiling: 4.175, rated: 4.45 } as const;

/** Above this ratio of measured to reported charge, or below its inverse, they disagree. */
const RATIO_OFF = 0.15;

/** `choices`' entry for `id`, else the first. */
export function described(choices: readonly Described[], id: string | null | undefined): Described {
  return choices.find((c) => c.id === id) ?? (choices[0] as Described);
}

/** Where the machine draws power from, in words. */
export function powerText(onBattery: boolean | null | undefined): string {
  if (onBattery === null || onBattery === undefined) return "power unknown";
  return onBattery ? "on battery" : "on AC";
}

/** How long the RTX has been awake, in the unit that reads best. */
export function awakeFor(seconds: number): string {
  return seconds < 5400 ? `${String(Math.round(seconds / 60))} min` : `${String(Math.round(seconds / 3600))} h`;
}

/**
 * Why the RTX is awake, the cause that wins first: a driver that never lets
 * it sleep, then a display lit on it, then what holds it open.
 */
export function rtxWhy(rtx: Rtx): string {
  if (rtx.runtime_d3 === false) {
    return "It can't sleep at all: the NVIDIA driver has runtime D3 off "
      + "(/proc/driver/nvidia/gpus/*/power says \"Disabled by default\"), so closing what holds it "
      + "changes nothing. NVIDIA's option for it is NVreg_DynamicPowerManagement=0x02, set in "
      + "/etc/modprobe.d, then a reboot.";
  }
  const displays = rtx.displays ?? [];
  const shown = displays.length
    ? `${displays.join(", ")} ${displays.length > 1 ? "are" : "is"} wired to the RTX: it stays awake while a display is lit there. `
    : "";
  return `${shown}Open on it: ${(rtx.holders ?? []).join(", ") || "nothing found"}.`;
}

/** Where `volts` sits on the bar, in percent of its track. */
export function voltsPosition(volts: number): number {
  return Math.max(0, Math.min(100, ((volts - VOLTS.min) / (VOLTS.rated - VOLTS.min)) * 100));
}

/** What the voltage shown means under the current flowing now. */
export function voltsNote(tel: Telemetry): string {
  if (tel.volts_per_cell === null || tel.volts_per_cell === undefined) return "";
  const ma = tel.current_ma ?? 0;
  if (ma > 0 && tel.status === "Discharging") {
    return `Under a ${String(ma)} mA load, so this reads low — terminal voltage includes the drop across the `
      + "pack's own resistance. It recovers when the load does.";
  }
  if (ma > 0 && tel.status === "Charging") {
    return `Charging at ${String(ma)} mA, so this reads high for the same reason. The resting voltage is lower than shown.`;
  }
  return "At rest, so this is close to the cells' true open-circuit voltage.";
}

/** The seam, said plainly: the OS reports charge moving and none is. Null while it isn't. */
export function fabricationText(tel: Telemetry): string | null {
  if (!tel.fabricating) return null;
  return `The battery is not charging. Current is 0 mA, and the reported figure has climbed `
    + `${String(tel.coulomb_claimed_mah ?? 0)} mAh since this leg began while ${String(tel.coulomb_measured_mah ?? 0)} mAh `
    + "actually moved. The charge ended; the number is still going up.";
}

/** Whether measured and reported charge disagree enough to flag. */
export function ratioOff(ratio: number | null | undefined): boolean {
  if (ratio === null || ratio === undefined) return false;
  return ratio < 1 - RATIO_OFF || ratio > 1 + RATIO_OFF;
}

/** A live figure as the cards show it: whole numbers as they are, else to `digits`. */
export function figure(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined) return "—";
  return Number.isInteger(value) ? String(value) : value.toFixed(digits);
}

/** A charging mode as its button names it: with the charge it stops at, where known. */
export function chargeChoice(mode: ChargeMode): Choice {
  const limit = mode.limit_pct ?? null;
  return { id: mode.id, name: limit === null ? mode.label : `${mode.label} · ${String(limit)} %` };
}
