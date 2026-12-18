// SPDX-License-Identifier: MIT
/**
 * The Performance section's state: the preset shown with its draft (lib/edit's
 * EditState), what the cards read beside the presets (the power groups, how
 * the tools last ran, the fan and dock profiles), each fetched again whenever
 * the daemon says it changed. And its writes: Apply, Save, Add, Rename,
 * Delete, and the dot that makes a preset its mode's active one.
 *
 * It outlives the section (App holds it), so a draft is still there when the
 * page is opened again, and the page doesn't reload over it.
 */
import {
  dockProfiles, fansFans, performanceActivatePreset, performanceApplyPreset, performanceDeletePreset,
  performancePowerLimits, performanceRenamePreset, performanceSavePreset, performanceToolRuns,
  type DockProfiles, type Fans, type Power, type PresetEdited, type PresetInfo, type ToolRun, type ToolUse,
} from "$client";
import { failureText } from "../lib/api";
import type { Daemon } from "../lib/daemon.svelte";
import { EditState } from "../lib/edit/editing.svelte";
import type { MenuItem, Notice } from "../lib/models";
import {
  coolView, draftLabel, hasDraft, saveBody, selected, selKey, settingsOf, shown, viewLabel,
  type PerfView, type PresetDraft, type ToolPart,
} from "./perf";

export class PerfPage {
  power = $state.raw<Power | null>(null);
  toolRuns = $state.raw<Readonly<Record<string, readonly ToolRun[]>>>({});
  fan = $state.raw<Fans | null>(null);
  dock = $state.raw<DockProfiles | null>(null);
  readonly edit: EditState<PresetDraft> = new EditState<PresetDraft>((d) => this.#label(d));
  /** How the bar's last action went: Apply, Save, Add, Rename, Delete. */
  barNotice = $state.raw<Notice | null>(null);

  readonly #daemon: Daemon;

  constructor(daemon: Daemon) {
    this.#daemon = daemon;
    daemon.holdReload(() => this.edit.unsaved);
  }

  /** What the section's functions work from, or null before the presets are read. */
  get view(): PerfView | null {
    const d = this.#daemon;
    if (!d.presets) return null;
    const e = this.edit;
    return {
      listing: d.presets, power: this.power, state: d.reply?.state ?? null, profile: d.reply?.profile ?? null,
      fan: this.fan, dock: this.dock, source: d.tel.power_source ?? d.presets.power_now ?? null,
      picked: e.picked, cool: e.view, draft: e.draft,
    };
  }

  #label(d: PresetDraft): string {
    const v = this.view;
    return v ? draftLabel(v, d) : d.id;
  }

  /** Fetches what the cards read now and whenever the daemon says it changed; returns the undo. */
  follow(): () => void {
    void this.#loadPower();
    void this.#loadFan();
    void this.#loadDock();
    const undo = [
      this.#daemon.events.onChanged(["performance", "system"], () => { void this.#loadPower(); }),
      this.#daemon.events.onChanged(["fans"], () => { void this.#loadFan(); }),
      this.#daemon.events.onChanged(["dock"], () => { void this.#loadDock(); }),
    ];
    return () => { for (const u of undo) u(); };
  }

  /** The power groups, and how the tools last ran (a guarded GET: what a program run as root printed). */
  async #loadPower(): Promise<void> {
    const client = this.#daemon.client;
    const [power, runs] = await Promise.all([performancePowerLimits({ client }), performanceToolRuns({ client })]);
    this.power = power.data ?? this.power;
    this.toolRuns = runs.data?.ok ? runs.data.runs : {};
  }

  async #loadFan(): Promise<void> {
    const { data } = await fansFans({ client: this.#daemon.client });
    this.fan = data ?? this.fan;
  }

  async #loadDock(): Promise<void> {
    const { data } = await dockProfiles({ client: this.#daemon.client });
    this.dock = data ?? this.dock;
  }

  /** Shows preset `id`; changes to another are dropped, and said. */
  select(id: string): void {
    const v = this.view;
    if (v && selKey(v) !== id) this.edit.pick(id);
  }

  /** Shows the settings for cooling `id`; changes to another's are dropped, and said. */
  showCooling(id: string): void {
    const v = this.view;
    if (v && coolView(v) !== id) this.edit.pick(this.edit.picked, id);
  }

  /** A change to what's shown: it goes to a draft of the preset shown, pinned as picked. */
  redraft(change: Partial<PresetDraft>): void {
    const v = this.view;
    if (!v) return;
    const id = selKey(v);
    const cooling = coolView(v);
    this.edit.picked = id;
    const d = this.edit.edit({ current: hasDraft(v), make: () => ({ ...shown(v), id, cooling }) });
    Object.assign(d, change);
  }

  /** The tools of `part` shown, copied, for a change. */
  #tools(part: ToolPart): ToolUse[] {
    const v = this.view;
    return v ? shown(v).tools[part].map((t) => ({ ...t })) : [];
  }

  #setTools(part: ToolPart, list: ToolUse[]): void {
    const v = this.view;
    if (v) this.redraft({ tools: { ...shown(v).tools, [part]: list } });
  }

  addTool(part: ToolPart, name: string): void {
    this.#setTools(part, [...this.#tools(part), { name, args: "" }]);
  }

  removeTool(part: ToolPart, i: number): void {
    this.#setTools(part, this.#tools(part).filter((_, j) => j !== i));
  }

  /** Tool `i` of `part` changed: its name, or its arguments as typed. */
  setTool(args: { part: ToolPart; i: number; change: Partial<ToolUse> }): void {
    this.#setTools(args.part, this.#tools(args.part).map((t, j) => (j === args.i ? { ...t, ...args.change } : t)));
  }

  /** What a preset edit did, from its reply: the presets taken in and `what` said, or why not. */
  #took(reply: { data?: PresetEdited; error?: unknown }, what: string): reply is { data: PresetEdited } {
    const { data, error } = reply;
    if (!data?.ok) {
      this.barNotice = { text: `failed: ${failureText(error ?? data)}`, bad: true };
      return false;
    }
    this.#daemon.tookPresets(data);
    this.barNotice = { text: what };
    return true;
  }

  /** Puts saved preset `p` in force by its own route, so it's the one running. */
  async #applyPreset(p: PresetInfo): Promise<void> {
    this.barNotice = { text: `applying ${p.name}…` };
    const { data, error } = await performanceApplyPreset({ client: this.#daemon.client, body: { preset: p.id } });
    if (data?.presets) this.#daemon.tookPresets(data);
    this.barNotice = data?.ok ? { text: `applied ${p.name}` } : { text: `failed: ${failureText(error ?? data)}`, bad: true };
  }

  /** Apply now: a preset as saved by its own route; a draft (or Custom) as settings, so what runs is Custom until it's saved. */
  async apply(): Promise<void> {
    const v = this.view;
    if (!v) return;
    const p = selected(v);
    if (!hasDraft(v) && p) {
      this.edit.picked = null;
      await this.#applyPreset(p);
      return;
    }
    await this.#daemon.applier.apply(settingsOf(v, $state.snapshot(shown(v))));
    if (!p) this.edit.draft = null;
  }

  /** Save: the draft into the user's preset shown, for the cooling shown. */
  async save(): Promise<void> {
    const v = this.view;
    const p = v && selected(v);
    const d = this.edit.draft;
    if (!v || !p || p.builtin || !d || !hasDraft(v)) return;
    const body = saveBody({ v, p, vs: $state.snapshot(d) });
    const label = viewLabel(v, p);
    const reply = await performanceSavePreset({ client: this.#daemon.client, body });
    if (this.#took(reply, `saved ${label}`)) this.edit.draft = null;
  }

  /** The answer to Add or Rename: `name` for the mode or the preset asked about. */
  async named(name: string): Promise<void> {
    const n = this.edit.naming;
    if (!n) return;
    const client = this.#daemon.client;
    if (n.op === "rename") {
      const reply = await performanceRenamePreset({ client, body: { id: n.subject, name } });
      if (this.#took(reply, `renamed to ${name}`)) this.edit.naming = null;
      return;
    }
    const reply = await performanceSavePreset({ client, body: { name, base: n.subject } });
    if (!this.#took(reply, `added ${name}: change its settings, then Save`)) return;
    this.edit.naming = null;
    this.edit.draft = null;
    this.edit.picked = reply.data.id ?? null;
  }

  async #remove(p: PresetInfo): Promise<void> {
    const reply = await performanceDeletePreset({ client: this.#daemon.client, body: { id: p.id } });
    if (this.#took(reply, `deleted ${p.name}`) && this.edit.picked === p.id) {
      this.edit.picked = null;
      this.edit.draft = null;
    }
  }

  /** The right-click menu on mode `mode`'s column (on preset `id`, if one): add one to it; rename or delete one of the user's. */
  menu(mode: string, id: string | null): MenuItem[] {
    const presets = this.#daemon.presets?.presets ?? [];
    const modeName = presets.find((x) => x.builtin && x.id === mode)?.name ?? mode;
    const p = id ? presets.find((x) => x.id === id) : undefined;
    const items: MenuItem[] = [{
      label: `Add a ${modeName} preset…`,
      run: () => { this.edit.ask({ op: "add", subject: mode, value: "",
        ask: `A new ${modeName} preset. Everything starts left to the system: change it below, then Save.` }); },
    }];
    if (!p || p.builtin) return items;
    items.push(
      { label: `Rename “${p.name}”…`,
        run: () => { this.edit.ask({ op: "rename", subject: p.id, value: p.label, ask: `A new name for ${p.name}.` }); } },
      { label: `Delete “${p.name}”`, danger: true, confirm: `Click again to delete “${p.name}”`,
        run: () => { void this.#remove(p); } },
    );
    return items;
  }

  /** The dot: makes preset `id` its mode's active one, without applying it. */
  async activate(id: string): Promise<void> {
    const presets = this.#daemon.presets?.presets ?? [];
    const p = presets.find((x) => x.id === id);
    if (!p || p.active) return;
    const { data, error } = await performanceActivatePreset({ client: this.#daemon.client, body: { id } });
    if (!data?.ok) {
      this.edit.say(`failed: ${failureText(error ?? data)}`, true);
      return;
    }
    this.#daemon.tookPresets(data);
    const mode = data.presets.find((x) => x.builtin && x.id === p.base)?.name ?? p.base;
    this.edit.say(`${p.name} is ${mode}'s active preset`);
  }
}
