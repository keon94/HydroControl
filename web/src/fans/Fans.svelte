<!-- SPDX-License-Identifier: MIT -->
<!--
  The fans: boost where the machine has it, what's in force, the profiles
  of a cooling, the curves of the one shown, and Undo and Save at the foot.
  The page makes and changes profiles; the preset in force picks one.
-->
<script lang="ts">
  import type { Daemon } from "../lib/daemon.svelte";
  import ActionBar from "../lib/edit/ActionBar.svelte";
  import { readFigure } from "../lib/models";
  import {
    backTo, barState, controlText, coolingChoices, coolingName, coolingNow, coolingShown, FAN_CARDS, fanSpec,
    hysteresisOf, inForce, minDuty, nameIn, otherCooling, presetInForce, profileChoices, profileLabel, selected,
    shown, systemLive, systemNote,
  } from "./fans";
  import type { FansPage } from "./fans.svelte";
  import BoostCard from "./BoostCard.svelte";
  import ChartCard from "./ChartCard.svelte";
  import ControlCard from "./ControlCard.svelte";
  import ProfilesCard from "./ProfilesCard.svelte";

  let { daemon, page }: { daemon: Daemon; page: FansPage } = $props();

  $effect(() => page.follow());

  const v = $derived(page.view);
  const s = $derived(v && shown(v));
  const bar = $derived(v && barState(v));
  const boost = $derived(!!daemon.reply?.status.machine.capabilities["fan_boost"]);
  const native = $derived(daemon.presets?.native_active ?? null);
  const nativeName = $derived(native && (daemon.presets?.native.find((m) => m.id === native)?.name ?? native));
  // System's charts: live only while the firmware has the fans; the others in the cooling in force.
  const live = $derived(v ? (s?.system ? systemLive(v) : !otherCooling(v)) : false);
  const cards = $derived(v ? FAN_CARDS.filter((c) => v.fan.fans.includes(c.id)) : []);
</script>

<div class="cards">
  {#if boost}
    <BoostCard on={!!daemon.reply?.state.fan_boost} mode={nativeName} notice={page.boostNotice}
      onflip={(on: boolean) => { void page.flipBoost(on); }} />
  {/if}
  {#if !v}
    <div class="card">reading fan state…</div>
  {:else if !v.fan.supported}
    <div class="card">
      <div class="kick">Fan control</div>
      <div class="lbl">The fans follow the machine's own curves. {v.fan.why ?? ""}</div>
    </div>
  {:else}
    {@const back = backTo(v)}
    <ControlCard fan={v.fan} label={controlText(v)} preset={presetInForce(daemon.presets)?.name ?? null}
      system={!inForce(v, coolingNow(v.fan))} minDuty={minDuty(v.fan)}
      back={back && nameIn(v, { name: back, c: coolingNow(v.fan) })}
      onback={() => { page.show(back, coolingNow(v.fan)); }} />
    <ProfilesCard coolings={coolingChoices(v.fan)} cooling={coolingShown(v)}
      coolingLabel={coolingName(v.fan, coolingShown(v))} profiles={profileChoices(v)} value={selected(v)}
      naming={page.edit.naming} notice={page.edit.notice}
      onpick={(id: string) => { page.show(id); }} oncool={(id: string) => { page.show(null, id); }}
      menu={(id: string) => page.menu(id)} onname={(name: string) => { void page.named(name); }}
      oncancel={() => { page.edit.naming = null; }} />
    {#if s}
      {#each cards as card, k (card.id)}
        <ChartCard title={card.name} spec={fanSpec({ v, card, tel: daemon.tel })}
          rpm={readFigure(daemon.tel, card.rpm)} {live} explain={k === 0}
          hysteresis={hysteresisOf(s.curves[card.id] ?? [])}
          systemNote={s.system ? systemNote(v) : null} builtin={s.builtin ? profileLabel(s) : null}
          onmove={(i: number, at: { t: number; y: number }) => { page.move({ id: card.id, i, at }); }}
          onhyst={(n: number) => { page.setHysteresis(card.id, n); }} />
      {/each}
    {:else}
      <div class="card"><div class="lbl">The curves in force are no profile's. Pick a profile to see its curves
        for {coolingName(v.fan, coolingShown(v))}.</div></div>
    {/if}
    {#if bar}
      <ActionBar name={bar.name} detail={bar.detail}
        undo={{ why: bar.undo, run: () => { page.edit.undo(); } }}
        save={{ why: bar.save, run: () => { void page.save(); } }} />
    {/if}
  {/if}
</div>

<style>
  .cards { display: flex; flex-direction: column; gap: 16px; }
</style>
