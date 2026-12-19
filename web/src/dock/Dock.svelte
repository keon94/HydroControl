<!-- SPDX-License-Identifier: MIT -->
<!--
  The cooling dock: its link, the dock profiles, the fan and pump of the
  one shown, the fill routine, Advanced (the address pinned), and Undo and
  Save at the foot. The page makes and changes profiles; the preset in
  force picks one.
-->
<script lang="ts">
  import type { Daemon } from "../lib/daemon.svelte";
  import ActionBar from "../lib/edit/ActionBar.svelte";
  import type { CurvePoint } from "../lib/models";
  import type { Device } from "./curves";
  import { barState, curveCard, inForce, presetName, profileChoices, selected } from "./dock";
  import type { DockPage } from "./dock.svelte";
  import AdvancedCard from "./AdvancedCard.svelte";
  import CurveCard from "./CurveCard.svelte";
  import FillCard from "./FillCard.svelte";
  import LinkCard from "./LinkCard.svelte";
  import ProfilesCard from "./ProfilesCard.svelte";

  let { daemon, page }: { daemon: Daemon; page: DockPage } = $props();

  $effect(() => page.follow());

  const DEVICES: readonly Device[] = ["fan", "pump"];
  const v = $derived(page.view);
  const status = $derived(page.status);
  const up = $derived(!!status?.present);
  const cards = $derived(v ? DEVICES.map((dev) => curveCard({ v, dev, tel: daemon.tel })) : []);
  const bar = $derived(v && barState(v, cards.find((c) => c.block)?.block ?? ""));
</script>

<div class="cards">
  {#if status}
    <LinkCard {status} notice={page.notices.link}
      onconnect={() => { void page.connect(); }} ondisconnect={() => { void page.disconnect(); }} />
  {:else}
    <div class="card">reading the dock…</div>
  {/if}
  {#if v?.profiles.supported}
    <ProfilesCard profiles={profileChoices(v)} value={selected(v)} live={inForce(v)} preset={presetName(daemon.presets)}
      naming={page.edit.naming} notice={page.edit.notice}
      onpick={(id: string) => { page.show(id); }} menu={(id: string) => page.menu(id)}
      onname={(name: string) => { void page.named(name); }} oncancel={() => { page.edit.naming = null; }} />
  {/if}
  {#each cards as card (card.dev)}
    <CurveCard {card} oncustom={(on: boolean) => { page.setCustom(card.dev, on); }}
      onmove={(i: number, at: CurvePoint) => { page.move({ dev: card.dev, i, at }); }}
      onadd={(at: CurvePoint) => { page.add(card.dev, at); }} ondrop={(i: number) => { page.drop(card.dev, i); }}
      onhyst={(n: number) => { page.setHysteresis(card.dev, n); }} />
  {/each}
  {#if status?.can_prime}
    {#if !up}<div class="lbl">Connect the dock to fill it.</div>{/if}
    <div class="ctl" inert={!up} aria-disabled={!up}>
      <FillCard {status} notice={page.notices.fill} onfill={(cancel: boolean) => { void page.fill(cancel); }} />
    </div>
  {/if}
  <div class="card">
    <div class="lbl">The dock never confirms a write: what's shown is what was <em>sent</em>.
      The profile in force is kept, and put back each time the dock connects. The temperature is
      read every 2 s; nothing is sent until a curve says something new.</div>
    {#if status?.last_notification}<div class="drift">last frame from dock: {status.last_notification}</div>{/if}
  </div>
  {#if status?.running}
    <AdvancedCard {status} notice={page.notices.address} onpin={(address: string | null) => page.pin(address)} />
  {/if}
  {#if bar && v?.profiles.supported}
    <ActionBar name={bar.name} detail={bar.detail}
      undo={{ why: bar.undo, run: () => { page.edit.undo(); } }}
      save={{ why: bar.save, run: () => { void page.save(); } }} />
  {/if}
</div>

<style>
  .cards { display: flex; flex-direction: column; gap: 16px; }
  .ctl[inert] { opacity: 0.45; filter: grayscale(1); }
  .drift { font: 400 11px var(--font-mono); color: var(--color-neutral-300); margin-top: 4px; }
</style>
