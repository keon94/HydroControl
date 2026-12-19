// SPDX-License-Identifier: MIT
/**
 * The Cooling dock section's state: the dock's profiles and its link's
 * status, fetched again whenever the daemon says the dock changed, and the
 * status again with each reading while the section is shown (what was last
 * sent, the flow meter and the fill routine move without a change said).
 * The profile shown and its draft are lib/edit's EditState.
 *
 * And its writes: Save, Add, Rename and Delete of dock profiles; Connect,
 * Disconnect and the fill routine, which talk to the dock itself; and the
 * address pinned under Advanced. Each says how it went.
 *
 * It outlives the section (App holds it), so a draft is still there when
 * the page is opened again, and the page doesn't reload over it.
 */
import {
  dockDeleteProfile, dockDisconnect, dockPinAddress, dockPrime, dockProfiles, dockReconnect, dockRenameProfile, dockSaveProfile,
  dockStatus, type Dock, type DockEdited, type DockProfile, type DockProfiles,
} from "$client";
import { failureText, noticeOf } from "../lib/api";
import type { Daemon } from "../lib/daemon.svelte";
import { EditState } from "../lib/edit/editing.svelte";
import type { CurvePoint, DockDraft, MenuItem, Notice } from "../lib/models";
import { addPoint, dropPoint, movePoint, type CurveBounds, type DockCurves, type Device } from "./curves";
import { boundsOf, curvesToAdd, draftOf, findProfile, shown, startCurves, type DockView } from "./dock";

export class DockPage {
  profiles = $state.raw<DockProfiles | null>(null);
  status = $state.raw<Dock | null>(null);
  readonly edit = new EditState<DockDraft>((d) => d.name);
  /** What Connect or Disconnect, the fill routine and pinning the address last said. */
  notices = $state<Record<"link" | "fill" | "address", Notice | null>>({ link: null, fill: null, address: null });

  readonly #daemon: Daemon;
  #reading = false;

  constructor(daemon: Daemon) {
    this.#daemon = daemon;
    daemon.holdReload(() => this.edit.unsaved);
  }

  /** What the section's functions work from, or null before the profiles are read. */
  get view(): DockView | null {
    if (!this.profiles) return null;
    return { profiles: this.profiles, status: this.status, picked: this.edit.picked, draft: this.edit.draft };
  }

  /**
   * Fetches the profiles and status now and whenever the daemon says the
   * dock or the presets changed, and the status with each reading; returns the undo.
   */
  follow(): () => void {
    void this.#loadProfiles();
    void this.#loadStatus();
    const events = this.#daemon.events;
    const undo = [
      events.onChanged(["dock", "performance"], () => { void this.#loadProfiles(); void this.#loadStatus(); }),
      events.on("telemetry", () => { void this.#loadStatus(); }),
    ];
    return () => { for (const u of undo) u(); };
  }

  async #loadProfiles(): Promise<void> {
    const { data } = await dockProfiles({ client: this.#daemon.client });
    this.profiles = data ?? this.profiles;
  }

  /** The status, unless a read is still out: a slow link doesn't pile them up. */
  async #loadStatus(): Promise<void> {
    if (this.#reading) return;
    this.#reading = true;
    try {
      const { data } = await dockStatus({ client: this.#daemon.client });
      this.status = data ?? this.status;
    } finally {
      this.#reading = false;
    }
  }

  /** Shows profile `name`; changes to another are dropped. */
  show(name: string): void {
    const v = this.view;
    if (v && shown(v).name !== name) this.edit.pick(name);
  }

  /** The draft an edit goes to, made from what's shown at the first one and pinned as picked; null for the dock's own. */
  #editable(): DockDraft | null {
    const v = this.view;
    const s = v && shown(v);
    if (!s || s.builtin) return null;
    this.edit.picked = s.name;
    return this.edit.edit({ current: s.draft, make: () => draftOf(s) });
  }

  /** Changes the draft's curves by `change`, where they can be edited (the daemon's limits known). */
  #change(change: (curves: DockCurves, bounds: CurveBounds) => DockCurves | null): void {
    const v = this.view;
    const bounds = v && boundsOf(v);
    const d = bounds && this.#editable();
    if (!d) return;
    const next = change($state.snapshot(d), bounds);
    if (!next) return;
    d.fan = next.fan;
    d.pump = next.pump;
  }

  /** Moves point `i` of curve `dev`; its neighbours make way. */
  move(args: { dev: Device; i: number; at: CurvePoint }): void {
    this.#change((curves, bounds) => movePoint({ curves, bounds, ...args }));
  }

  /** Adds a point to curve `dev` at `at`, where one can go. */
  add(dev: Device, at: CurvePoint): void {
    this.#change((curves, bounds) => addPoint({ curves, dev, at, bounds }));
  }

  /** Takes point `i` off curve `dev`, unless it's the last. */
  drop(dev: Device, i: number): void {
    this.#change((curves) => dropPoint({ curves, dev, i }));
  }

  /** Puts device `dev` on a curve (the daemon's default to start from), or back on the system's. */
  setCustom(dev: Device, on: boolean): void {
    const v = this.view;
    if (!v || on === (shown(v)[dev] !== null)) return;
    const start = on ? startCurves(this.status) : { fan: null, pump: null };
    const d = start && this.#editable();
    if (!start || !d) return;
    if (dev === "fan") d.fan = start.fan;
    else d.pump = start.pump;
  }

  /** Sets curve `dev`'s hysteresis. */
  setHysteresis(dev: Device, n: number): void {
    const curve = this.#editable()?.[dev];
    if (curve) curve.hysteresis_c = n;
  }

  /** A reply about dock profiles: taken in, or why not said. */
  #took(data: DockEdited | undefined, error: unknown): data is DockEdited {
    if (!data?.ok) {
      this.edit.say(`failed: ${failureText(error ?? data)}`, true);
      return false;
    }
    this.profiles = data;
    this.edit.naming = null;
    return true;
  }

  /** Save: the draft into the user's profile; the one in force is sent to the dock too (`live`). */
  async save(): Promise<void> {
    const v = this.view;
    const d = this.edit.draft;
    if (!v || !d || shown(v).builtin) return;
    const body = $state.snapshot(d);
    const { data, error } = await dockSaveProfile({ client: this.#daemon.client, body });
    if (!this.#took(data, error)) return;
    this.edit.draft = null;
    if (data.live !== undefined && data.live !== null) await this.#loadStatus();
    if (data.live === false) this.edit.say(`saved ${data.name}, but the dock's link didn't take it: see the logs`, true);
    else this.edit.say(data.live ? `saved ${data.name}: in force, sent to the dock` : `saved ${data.name}`);
  }

  /** The answer to Add or Rename: `name` for the profile asked about. */
  async named(name: string): Promise<void> {
    const n = this.edit.naming;
    const v = this.view;
    if (!n || !v) return;
    const client = this.#daemon.client;
    if (n.op === "rename") {
      const { data, error } = await dockRenameProfile({ client, body: { name: n.subject, to: name } });
      if (!this.#took(data, error)) return;
      if (this.edit.picked === n.subject) this.edit.picked = data.name;
      if (this.edit.draft?.name === n.subject) this.edit.draft.name = data.name;
      this.edit.say(`renamed to ${data.name}`);
      return;
    }
    const curves = $state.snapshot(curvesToAdd(v, n.subject));
    const { data, error } = await dockSaveProfile({ client, body: { name, new: true, ...curves } });
    if (!this.#took(data, error)) return;
    this.edit.draft = null;
    this.edit.picked = data.name;
    this.edit.say(`added ${data.name}: change its fan and pump, then Save`);
  }

  async #remove(p: DockProfile): Promise<void> {
    const { data, error } = await dockDeleteProfile({ client: this.#daemon.client, body: { name: p.name } });
    if (!this.#took(data, error)) return;
    if (this.edit.picked === p.name) this.edit.picked = null;
    if (this.edit.draft?.name === p.name) this.edit.draft = null;
    this.edit.say(`deleted ${p.name}`);
  }

  /** The right-click menu on profile `name`: add one from it; rename or delete one of the user's. */
  menu(name: string): MenuItem[] {
    const v = this.view;
    const p = v && findProfile(v, name);
    if (!p) return [];
    const items: MenuItem[] = [{
      label: `Add a profile from ${p.name}…`,
      run: () => { this.edit.ask({ op: "add", subject: name, value: "",
        ask: `A new dock profile, starting from the fan and pump of ${p.name}.` }); },
    }];
    if (p.builtin) return items;
    items.push(
      { label: `Rename “${p.name}”…`, run: () => { this.edit.ask({ op: "rename", subject: name, value: p.name,
        ask: `A new name for ${p.name}. The presets that use it follow.` }); } },
      { label: `Delete “${p.name}”`, danger: true, confirm: `Click again to delete “${p.name}”`,
        run: () => { void this.#remove(p); } },
    );
    return items;
  }

  /** Connects to the dock: a rescan, then the link; it can take a while. */
  async connect(): Promise<void> {
    this.notices.link = { text: "scanning for the dock…" };
    const { data, error } = await dockReconnect({ client: this.#daemon.client });
    this.status = data ?? this.status;
    this.notices.link = noticeOf({ ok: !!data?.ok, done: "connected", error: error ?? data });
  }

  /** Drops the dock's link; it stays dropped until Connect. */
  async disconnect(): Promise<void> {
    this.notices.link = { text: "disconnecting…" };
    const { data, error } = await dockDisconnect({ client: this.#daemon.client });
    if (data && data.running) this.status = data;
    this.notices.link = noticeOf({ ok: !!data?.ok, done: "disconnected — it stays so until Connect", error: error ?? data });
  }

  /** Starts the dock's fill routine, or with `cancel` stops it. */
  async fill(cancel: boolean): Promise<void> {
    this.notices.fill = { text: cancel ? "stopping…" : "starting…" };
    const { data, error } = await dockPrime({ client: this.#daemon.client, body: cancel ? { cancel: true } : {} });
    this.status = data ?? this.status;
    this.notices.fill = noticeOf({ ok: !!data?.ok, done: cancel ? "stopped: the curves are back" : "filling", error: error ?? data });
  }

  /**
   * Pins the dock's address, or with null unpins it: the link then connects
   * to that address alone. Whether the daemon took it.
   */
  async pin(address: string | null): Promise<boolean> {
    this.notices.address = { text: address ? "pinning…" : "unpinning…" };
    const { data, error } = await dockPinAddress({ client: this.#daemon.client, body: { address } });
    if (data && data.running) this.status = data;
    const done = address ? `pinned: the link connects to ${address} alone` : "unpinned: the dock is found by its name";
    this.notices.address = noticeOf({ ok: !!data?.ok, done, error: error ?? data });
    return !!data?.ok;
  }
}
