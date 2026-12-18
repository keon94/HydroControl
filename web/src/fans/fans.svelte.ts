// SPDX-License-Identifier: MIT
/**
 * The Fans section's state: the daemon's fans, fetched again whenever it
 * says they changed, and the profile shown with its draft (lib/edit's
 * EditState). And its writes: Save, Add, Rename, Delete, and fan boost,
 * each with the line that says how it went.
 *
 * It outlives the section (App holds it), so a draft is still there when
 * the page is opened again, and the page doesn't reload over it.
 */
import {
  fansDeleteProfile, fansFans, fansRenameProfile, fansSaveProfile, performanceApplyNative,
  type FanEdited, type FanProfile, type Fans,
} from "$client";
import { failureText } from "../lib/api";
import type { Daemon } from "../lib/daemon.svelte";
import { EditState } from "../lib/edit/editing.svelte";
import type { MenuItem, Notice } from "../lib/models";
import {
  coolingName, coolingShown, curvesToAdd, draftOf, FAN_SYSTEM, findProfile, moveFanPoint, profileLabel, selected,
  shown, withHysteresis, type FanDraft, type FanView,
} from "./fans";

export class FansPage {
  fan = $state.raw<Fans | null>(null);
  readonly edit = new EditState<FanDraft>((d) => d.name);
  boostNotice = $state.raw<Notice | null>(null);

  readonly #daemon: Daemon;

  constructor(daemon: Daemon) {
    this.#daemon = daemon;
    daemon.holdReload(() => this.edit.unsaved);
  }

  /** What the section's functions work from, or null before the fans are read. */
  get view(): FanView | null {
    if (!this.fan) return null;
    const e = this.edit;
    return { fan: this.fan, presets: this.#daemon.presets, picked: e.picked, cool: e.view, draft: e.draft };
  }

  /** Fetches the fans now and whenever the daemon says they changed; returns the undo. */
  follow(): () => void {
    void this.#load();
    return this.#daemon.events.onChanged(["fans"], () => { void this.#load(); });
  }

  async #load(): Promise<void> {
    const { data } = await fansFans({ client: this.#daemon.client });
    this.fan = data ?? this.fan;
  }

  /** Shows profile `name` (FAN_SYSTEM for System; null: the one in force) of cooling `c`. */
  show(name: string | null, c?: string): void {
    const v = this.view;
    // Not read yet (opened from another page): picked as asked, shown once they are.
    if (!v) {
      this.edit.pick(name, c);
      return;
    }
    const view = c ?? coolingShown(v);
    if (selected(v) === name && coolingShown(v) === view) return;
    this.edit.pick(name, view);
  }

  /** The draft an edit of fan `id` goes to, made from what's shown at the first one and pinned as picked. */
  #editable(): FanDraft | null {
    const v = this.view;
    const s = v && shown(v);
    if (!v || !s || s.system || s.builtin) return null;
    this.edit.picked = s.name;
    return this.edit.edit({ current: s.draft, make: () => draftOf(v, s) });
  }

  /** Moves point `i` of fan `id`'s curve; its neighbours make way. */
  move(args: { id: string; i: number; at: { t: number; y: number } }): void {
    const d = this.#editable();
    const points = d?.curves[args.id];
    if (!d || !points || !this.fan) return;
    d.curves[args.id] = moveFanPoint({ points, i: args.i, at: args.at, fan: this.fan });
  }

  /** Sets fan `id`'s hysteresis: every rising point steps down `n` °C below where it stepped up. */
  setHysteresis(id: string, n: number): void {
    const d = this.#editable();
    const points = d?.curves[id];
    if (d && points) d.curves[id] = withHysteresis(points, n);
  }

  /** A reply about fan profiles: taken in, or why not said. */
  #took(data: FanEdited | undefined, error: unknown): data is FanEdited {
    if (!data?.ok) {
      this.edit.say(`failed: ${failureText(error ?? data)}`, true);
      return false;
    }
    this.fan = data;
    this.edit.naming = null;
    return true;
  }

  /** Save: the draft into the user's profile; the one in force is written to the fans too (`live`). */
  async save(): Promise<void> {
    const d = this.edit.draft;
    if (!d) return;
    const body = { name: d.name, cooling: d.cooling, curves: $state.snapshot(d.curves) };
    const { data, error } = await fansSaveProfile({ client: this.#daemon.client, body });
    if (!this.#took(data, error)) return;
    this.edit.draft = null;
    if (data.live === false) this.edit.say(`saved ${data.name}, but the fans weren't written: see the logs`, true);
    else this.edit.say(data.live ? `saved ${data.name}: in force, written to the fans`
      : `saved ${data.name} for ${coolingName(data, d.cooling)}`);
  }

  /** The answer to Add or Rename: `name` for the profile asked about. */
  async named(name: string): Promise<void> {
    const n = this.edit.naming;
    const v = this.view;
    if (!n || !v) return;
    const client = this.#daemon.client;
    const cooling = coolingShown(v);
    if (n.op === "rename") {
      const { data, error } = await fansRenameProfile({ client, body: { name: n.subject, to: name, cooling } });
      if (!this.#took(data, error)) return;
      if (this.edit.picked === n.subject) this.edit.picked = data.name;
      if (this.edit.draft?.name === n.subject) this.edit.draft.name = data.name;
      this.edit.say(`renamed to ${data.name}`);
      return;
    }
    const curves = $state.snapshot(curvesToAdd(v, n.subject));
    const { data, error } = await fansSaveProfile({ client, body: { name, new: true, cooling, curves } });
    if (!this.#took(data, error)) return;
    this.edit.draft = null;
    this.edit.picked = data.name;
    this.edit.say(`added ${data.name}: change its curves, then Save`);
  }

  async #remove(p: FanProfile): Promise<void> {
    const v = this.view;
    if (!v) return;
    const body = { name: p.name, cooling: coolingShown(v) };
    const { data, error } = await fansDeleteProfile({ client: this.#daemon.client, body });
    if (!this.#took(data, error)) return;
    if (this.edit.picked === p.name) this.edit.picked = null;
    if (this.edit.draft?.name === p.name) this.edit.draft = null;
    this.edit.say(`deleted ${p.name}`);
  }

  /** The right-click menu on profile `name`: add one from it; rename or delete one of the user's. */
  menu(name: string): MenuItem[] {
    const v = this.view;
    const p = v && name !== FAN_SYSTEM ? findProfile(v, name) : null;
    if (!v || !p) return [];
    const label = profileLabel(p);
    const items: MenuItem[] = [{
      label: `Add a profile from ${label}…`,
      run: () => { this.edit.ask({ op: "add", subject: name, value: "",
        ask: `A new profile for ${coolingName(v.fan, coolingShown(v))}, starting from the curves of ${label}.` }); },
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

  /** Fan boost on or off, in the machine's mode in force. */
  async flipBoost(on: boolean): Promise<void> {
    const mode = this.#daemon.presets?.native_active;
    if (!mode) return;
    this.boostNotice = { text: "applying…" };
    const { data, error } = await performanceApplyNative({ client: this.#daemon.client, body: { mode, boost: on } });
    this.boostNotice = data?.ok ? { text: `fan boost ${data.boost ? "on" : "off"}` }
      : { text: `failed: ${failureText(error ?? data)}`, bad: true };
  }
}
