<!-- SPDX-License-Identifier: MIT -->
<!--
  The dock's fan or pump: the system's (nothing sent) or a curve of the
  profile shown, what was last sent while it's in force, and, on a curve,
  its chart and hysteresis. The pump's says what its stop step is for, why
  a curve can't be saved, and the cautions of the steps it reaches. The
  dock's own profile is read-only: a tag says which it is, nothing to press.
-->
<script lang="ts">
  import Segmented from "../lib/controls/Segmented.svelte";
  import CurveChart from "../lib/edit/CurveChart.svelte";
  import HystField from "../lib/edit/HystField.svelte";
  import type { CurvePoint } from "../lib/models";
  import type { CurveCardView } from "./dock";

  let { card, oncustom, onmove, onadd, ondrop, onhyst }: {
    card: CurveCardView; oncustom: (on: boolean) => void;
    onmove: (i: number, at: CurvePoint) => void; onadd: (at: CurvePoint) => void; ondrop: (i: number) => void;
    onhyst: (n: number) => void;
  } = $props();

  const modes = $derived([
    { id: "system", name: "System" },
    { id: "custom", name: "Custom", refused: card.canCustom ? undefined : "The dock's default curve isn't known yet" },
  ]);
  const what = $derived(card.title.toLowerCase());
</script>

<div class="card">
  <div class="row">
    <div class="kick">{card.title}</div>
    <span class="end">
      {#if card.sent !== null}<span class="kv">sent {card.sent}</span>{/if}
      {#if card.builtin}
        <span class="tag">{card.custom ? "Custom" : "System"}</span>
      {:else}
        <Segmented choices={modes} value={card.custom ? "custom" : "system"} label="{card.title} control"
          onpick={(id: string) => { oncustom(id === "custom"); }} />
      {/if}
    </span>
  </div>
  <div class="lbl">
    {#if card.custom}
      Follows the hotter of the CPU and GPU, now <b>{card.hot}</b>.
    {:else}
      Nothing is sent: the {what} stays at what the dock is set to on connect{card.dflt ? ` (${card.dflt})` : ""},
      or at what other software sets.
    {/if}
    {#if card.builtin}{card.name} is the dock's own and can't change: right-click it to add a profile of your own.{/if}
  </div>
  {#if card.custom}
    <CurveChart spec={card.spec} label="Dock {what} curve" {onmove} {onadd} {ondrop} />
    <div class="lbl">
      {card.dev === "fan" ? "Temperature °C across, fan % up."
        : "Temperature °C across, pump step up: the step holds from its point to the next."}
      {card.spec.readonly ? "" : "Drag a point either way; double-click to add a point or take one away."}
    </div>
    {#if card.offNote}<div class="lbl">{card.offNote}</div>{/if}
    {#if card.block}<div class="drift bad" role="alert">{card.block}</div>{/if}
    {#if card.cautions.length}
      <div class="drift">{#each card.cautions as c (c)}<div>{c}</div>{/each}</div>
    {/if}
    {#if card.voltsUnknown}<div class="lbl">The voltage of each step isn't known yet; it shows here once it is.</div>{/if}
    <HystField value={card.hysteresis} min={0} max={card.hystMax} disabled={card.spec.readonly} onset={onhyst} />
  {/if}
</div>

<style>
  .end { margin-left: auto; display: flex; align-items: center; gap: 12px; }
  .end :global(.seg) { align-self: auto; }
  .tag {
    display: inline-flex; align-items: center; font: 400 11px var(--font-mono);
    padding: 2px 8px; border-radius: 4px; background: var(--surface-2); color: var(--muted);
  }
  b { color: var(--fg); font-weight: 500; }
  .drift { font: 400 11px var(--font-mono); color: var(--color-neutral-300); margin-top: 4px; }
  .drift.bad { color: var(--danger); font-weight: 600; }
</style>
