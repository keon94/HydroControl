// SPDX-License-Identifier: MIT
/**
 * What the Battery section shows beyond the daemon's state: Power Saver and
 * the lighting on battery, each fetched again whenever the daemon says the
 * battery changed. And its writes, each with the line that says how it went.
 * Settings the profile keeps (the charging mode, the threshold) go through
 * the daemon's applier, whose banner says how they went.
 */
import {
  batteryLighting, batterySaver, batterySetLighting, batterySetSaver, systemSetChargeEstimate,
  type BatteryLighting, type PowerSaver,
} from "$client";
import { noticeOf } from "../lib/api";
import type { Daemon } from "../lib/daemon.svelte";
import type { Notice } from "../lib/models";

export class BatteryPage {
  saver = $state.raw<PowerSaver | null>(null);
  lighting = $state.raw<BatteryLighting | null>(null);
  notices = $state<Record<"saver" | "lighting" | "estimate", Notice | null>>(
    { saver: null, lighting: null, estimate: null });

  readonly #daemon: Daemon;

  constructor(daemon: Daemon) {
    this.#daemon = daemon;
  }

  /** Fetches the section's parts now and whenever the daemon says they changed; returns the undo. */
  follow(): () => void {
    // The stream says every part changed only when it connects: a section
    // opened after that loads its own now.
    void this.#load();
    return this.#daemon.events.onChanged(["battery"], () => { void this.#load(); });
  }

  async #load(): Promise<void> {
    const client = this.#daemon.client;
    const [saver, lighting] = await Promise.all([batterySaver({ client }), batteryLighting({ client })]);
    this.saver = saver.data ?? this.saver;
    this.lighting = lighting.data ?? this.lighting;
  }

  /** Sets Power Saver's mode: the server applies it before it answers. */
  async setSaver(mode: string): Promise<void> {
    const { data, error } = await batterySetSaver({ client: this.#daemon.client, body: { mode } });
    if (data?.mode) this.saver = data;
    this.notices.saver = data?.ok ? null : noticeOf({ ok: false, done: "", error: error ?? data });
  }

  /** Sets what happens to the lights on battery; says what was done now. */
  async setLighting(mode: string): Promise<void> {
    const { data, error } = await batterySetLighting({ client: this.#daemon.client, body: { mode } });
    if (data?.mode) this.lighting = data;
    const done = data?.result?.actions?.join(" · ") || "saved";
    this.notices.lighting = noticeOf({ ok: !!data?.ok, done, error: error ?? data });
  }

  /** Sets how many of the EC's steps the battery's rate is averaged over. */
  async setSamples(samples: number): Promise<void> {
    const { data, error } = await systemSetChargeEstimate({ client: this.#daemon.client, body: { samples } });
    this.notices.estimate = noticeOf({ ok: !!data?.ok, done: `Averaged over ${String(samples)} steps`, error: error ?? data });
  }

  /** Writes the charging mode or threshold into the profile, through the daemon's applier. */
  async applyCharge(settings: { charge_profile?: string; charge_threshold?: number }): Promise<void> {
    await this.#daemon.applier.apply(settings);
  }
}
