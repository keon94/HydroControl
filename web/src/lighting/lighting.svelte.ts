// SPDX-License-Identifier: MIT
/**
 * The Lighting section's state: what the daemon says of the lights (which
 * are there, the keyboard's effects, the dock and its light), what has been
 * picked and not yet sent, and the writes, each with the line that says how
 * it went.
 *
 * The keyboard can't be read back, so its views keep what was picked here
 * for as long as the page is open, across sections; the lightbar's settings
 * are the profile's until one is changed.
 */
import {
  dockLight, dockStatus, lightingLightbar, lightingEffect, lightingEffects, lightingOff, lightingPerKey, lightingStatus,
  type Dock, type Light, type RgbStatus,
} from "$client";
import { noticeOf } from "../lib/api";
import type { Daemon } from "../lib/daemon.svelte";
import type { LightbarDraft, DockLightDraft, KeyboardDraft, KeyboardTab, Notice } from "../lib/models";
import { KEYS, paintAll } from "./keys";
import { appliedText, lightbarFromProfile, dockLightShown, KEYBOARD_START, shownEffect, wireSpeed } from "./lighting";
import { KeyPainter } from "./painter.svelte";

const APPLYING: Notice = { text: "applying…" };

export class LightingPage {
  status = $state.raw<RgbStatus | null>(null);
  effects = $state.raw<Readonly<Record<string, readonly string[]>> | null>(null);
  dock = $state.raw<Dock | null>(null);
  tab = $state<KeyboardTab>("effect");
  keyboard = $state.raw<KeyboardDraft>(KEYBOARD_START);
  lightbarDraft = $state.raw<LightbarDraft | null>(null);
  dockDraft = $state.raw<DockLightDraft | null>(null);
  notices = $state<Record<"keyboard" | "lightbar" | "dock", Notice | null>>({ keyboard: null, lightbar: null, dock: null });
  readonly painter = new KeyPainter();

  readonly #daemon: Daemon;

  constructor(daemon: Daemon) {
    this.#daemon = daemon;
  }

  /** The lightbar as shown: as edited, else as the profile keeps it. */
  get lightbar(): LightbarDraft {
    return this.lightbarDraft ?? lightbarFromProfile(this.#daemon.reply?.profile);
  }

  /** The dock's light as shown: as edited, else as the dock keeps it. Null without the dock. */
  get dockLight(): DockLightDraft | null {
    return this.dock ? dockLightShown(this.dock, this.dockDraft) : null;
  }

  /** The keyboard effect shown: the one picked, if the keyboard has it. */
  get effect(): string {
    return shownEffect({ params: this.effects, picked: this.keyboard.effect });
  }

  /** Fetches the section's parts now and whenever the daemon says they changed; returns the undo. */
  follow(): () => void {
    // The stream says every part changed only when it connects: a section
    // opened after that loads its own now.
    void this.#loadLights();
    void this.#loadDock();
    const undo = [
      this.#daemon.events.onChanged(["lighting"], () => { void this.#loadLights(); }),
      this.#daemon.events.onChanged(["dock"], () => { void this.#loadDock(); }),
    ];
    return () => { for (const u of undo) u(); };
  }

  async #loadLights(): Promise<void> {
    const client = this.#daemon.client;
    // The effects are the library's table: asked for until they arrive, then kept.
    const [status, effects] = await Promise.all([
      lightingStatus({ client }), this.effects ? null : lightingEffects({ client })]);
    this.status = status.data ?? this.status;
    this.effects = effects?.data ?? this.effects;
  }

  async #loadDock(): Promise<void> {
    const { data } = await dockStatus({ client: this.#daemon.client });
    this.dock = data ?? this.dock;
  }

  /** Shows the keyboard's view `tab`; the last view's line goes with it. */
  show(tab: KeyboardTab): void {
    this.tab = tab;
    this.notices.keyboard = null;
  }

  editKeyboard(change: Partial<KeyboardDraft>): void {
    this.keyboard = { ...this.keyboard, ...change };
  }

  editLightbar(change: Partial<LightbarDraft>): void {
    this.lightbarDraft = { ...this.lightbar, ...change };
  }

  editDockLight(change: Partial<DockLightDraft>): void {
    const shown = this.dockLight;
    if (shown) this.dockDraft = { ...shown, ...change };
  }

  /** Writes the painted keys. */
  async applyPerKey(): Promise<void> {
    await this.#writeKeys({ ...this.painter.colors });
  }

  /** Writes one colour to every key, and paints the editor's keys with it once it took. */
  async applyStatic(): Promise<void> {
    const color = this.keyboard.staticColor;
    if (await this.#writeKeys(paintAll(KEYS, color), color)) this.painter.setAll(color);
  }

  /** The per-key write, with the brightness and switches picked; whether it took. */
  async #writeKeys(colors: Record<string, string>, color?: string): Promise<boolean> {
    this.notices.keyboard = APPLYING;
    const { brightness, save, correct } = this.keyboard;
    const { data, error } = await lightingPerKey({
      client: this.#daemon.client, body: { colors, brightness, save, correct } });
    const done = data ? appliedText({ keys: data.keys, saved: data.saved, ...(color ? { color } : {}) }) : "";
    this.notices.keyboard = noticeOf({ ok: !!data?.ok, done, error: error ?? data });
    return !!data?.ok;
  }

  /** Runs the effect picked, in its colour slot, at the brightness and speed picked. */
  async applyEffect(): Promise<void> {
    this.notices.keyboard = APPLYING;
    const { brightness, effectColor, save, speed } = this.keyboard;
    const name = this.effect;
    const { data, error } = await lightingEffect({
      client: this.#daemon.client, body: { name, brightness, color_idx: effectColor, save, speed: wireSpeed(speed) } });
    this.notices.keyboard = noticeOf({ ok: !!data?.ok, done: `applied ${name}`, error: error ?? data });
  }

  /** Turns every key dark; it stays so on battery and after sleep. */
  async turnOff(): Promise<void> {
    this.notices.keyboard = { text: "turning off…" };
    const { data, error } = await lightingOff({ client: this.#daemon.client });
    this.notices.keyboard = noticeOf({ ok: !!data?.ok, done: "keyboard off", error: error ?? data });
  }

  /** Sends the lightbar as shown; the daemon keeps it in the profile. */
  async applyLightbar(): Promise<void> {
    this.notices.lightbar = APPLYING;
    const { mode, color, brightness, speed } = this.lightbar;
    const { data, error } = await lightingLightbar({
      client: this.#daemon.client, body: { mode, color, brightness, speed: wireSpeed(speed) } });
    this.notices.lightbar = noticeOf({ ok: !!data?.ok, done: `lightbar → ${mode}`, error: error ?? data });
  }

  /** Sends the dock's light as shown; the service keeps it, and sends it when the dock connects. */
  async applyDockLight(): Promise<void> {
    const shown = this.dockLight;
    if (!shown) return;
    this.notices.dock = APPLYING;
    const body: Light = shown.effect === "system" || shown.effect === "off" ? { effect: shown.effect } : shown;
    const { data, error } = await dockLight({ client: this.#daemon.client, body });
    if (data?.ok) {
      this.dock = data;
      this.dockDraft = null;
    }
    const done = `dock light → ${shown.effect}${data?.present ? "" : " (sent when it connects)"}`;
    this.notices.dock = noticeOf({ ok: !!data?.ok, done, error: error ?? data });
  }
}
