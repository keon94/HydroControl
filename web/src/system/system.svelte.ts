// SPDX-License-Identifier: MIT
/**
 * What the System section shows beyond the daemon's state: the lock keys,
 * the colour profile, what boot found and the GPU's mode, each fetched again
 * whenever the daemon says something changed. And its writes, each with the
 * line that says how it went.
 */
import {
  deskFetchIcc, deskIcc, deskLocks, deskSetLock, performanceGpuMode, performanceSetGpuMode,
  performanceSetPresetOnPower, systemFoundAtBoot,
  type Found, type Gpu, type Icc, type Locks,
} from "$client";
import { noticeOf } from "../lib/api";
import { LOCK_KEYS, POWER_SOURCES } from "../lib/consts";
import type { Daemon } from "../lib/daemon.svelte";
import type { Notice } from "../lib/models";
import { KEEP_RUNNING, lockValue, pickName, type LockPick } from "./system";

/** A GPU mode picked but not yet written: it waits for a confirmation. */
export interface GpuPending {
  readonly id: string;
  readonly acknowledged: boolean;
}

export class SystemPage {
  locks = $state.raw<Locks | null>(null);
  icc = $state.raw<Icc | null>(null);
  found = $state.raw<Found | null>(null);
  gpu = $state.raw<Gpu | null>(null);
  gpuPending = $state.raw<GpuPending | null>(null);
  notices = $state<Record<"locks" | "icc" | "gpu" | "onPower", Notice | null>>(
    { locks: null, icc: null, gpu: null, onPower: null });

  readonly #daemon: Daemon;

  constructor(daemon: Daemon) {
    this.#daemon = daemon;
  }

  /** Fetches the section's parts now and whenever the daemon says they changed; returns the undo. */
  follow(): () => void {
    // The stream says every part changed only when it connects: a section
    // opened after that loads its own now.
    void this.#load();
    return this.#daemon.events.onChanged(["system", "desk", "performance"], () => { void this.#load(); });
  }

  async #load(): Promise<void> {
    const client = this.#daemon.client;
    const [locks, icc, found, gpu] = await Promise.all([
      deskLocks({ client }), deskIcc({ client }), systemFoundAtBoot({ client }), performanceGpuMode({ client })]);
    this.locks = locks.data ?? this.locks;
    this.icc = icc.data ?? this.icc;
    this.found = found.data ?? this.found;
    this.gpu = gpu.data ?? this.gpu;
  }

  async setLock(lock: "num" | "caps", pick: LockPick): Promise<void> {
    const { data, error } = await deskSetLock({ client: this.#daemon.client, body: { lock, on: lockValue(pick) } });
    if (data?.locks) this.locks = data.locks;
    const name = LOCK_KEYS.find((k) => k.id === lock)?.name ?? lock;
    this.notices.locks = noticeOf({ ok: !!data?.ok, done: `${name}: ${pick === "none" ? "left to the desktop" : pick}`, error: error ?? data });
  }

  async fetchIcc(): Promise<void> {
    this.notices.icc = { text: "asking the maker's server…" };
    const { data, error } = await deskFetchIcc({ client: this.#daemon.client });
    if (data?.icc) this.icc = data.icc;
    this.notices.icc = noticeOf({ ok: !!data?.ok, done: "stored", error: error ?? data });
  }

  async setOnPower(source: string, id: string | null): Promise<void> {
    const presets = this.#daemon.presets?.presets ?? [];
    const { data, error } = await performanceSetPresetOnPower({ client: this.#daemon.client, body: { source, id } });
    const what = id ? pickName({ presets, id }) : KEEP_RUNNING.toLowerCase();
    this.notices.onPower = noticeOf({ ok: !!data?.ok, done: `on ${POWER_SOURCES[source] ?? source}: ${what}`, error: error ?? data });
  }

  /** Picks GPU mode `id`: nothing is written until it is confirmed. */
  pickGpu(id: string): void {
    this.notices.gpu = null;
    this.gpuPending = id === this.gpu?.mode ? null : { id, acknowledged: false };
  }

  acknowledgeGpu(acknowledged: boolean): void {
    if (this.gpuPending) this.gpuPending = { ...this.gpuPending, acknowledged };
  }

  cancelGpu(): void {
    this.gpuPending = null;
    this.notices.gpu = null;
  }

  /** Writes the picked GPU mode to the firmware, for the next boot. */
  async confirmGpu(): Promise<void> {
    const pending = this.gpuPending;
    if (!pending) return;
    this.notices.gpu = { text: "writing firmware…" };
    const { data, error } = await performanceSetGpuMode({
      client: this.#daemon.client,
      body: { mode: pending.id, confirm: true, acknowledge_risks: pending.acknowledged },
    });
    if (data?.ok) this.gpuPending = null;
    const done = data ? `${data.message || "written — reboot to apply"}${data.recovery ? `  ${data.recovery}` : ""}` : "";
    this.notices.gpu = noticeOf({ ok: !!data?.ok, done, error });
  }
}
