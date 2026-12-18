<!-- SPDX-License-Identifier: MIT -->
<!--
  One fan's curve: duty % against temperature, its measured rpm beside it
  while the machine is on it, and its hysteresis: a slider for the user's
  profiles; for the machine's own and System, what it is, in words.
-->
<script lang="ts">
  import CurveChart from "../lib/edit/CurveChart.svelte";
  import HystField from "../lib/edit/HystField.svelte";
  import type { CurveSpec } from "../lib/models";

  let { title, spec, rpm, live, explain, hysteresis, systemNote, builtin, onmove, onhyst }: {
    title: string; spec: CurveSpec; rpm: number | null; live: boolean; explain: boolean; hysteresis: number;
    /** System's: no curve, and why, in place of the hysteresis. */
    systemNote: string | null;
    /** The machine's own profile shown, by name: its hysteresis said, not set. */
    builtin: string | null;
    onmove: (i: number, at: { t: number; y: number }) => void; onhyst: (n: number) => void;
  } = $props();
</script>

<div class="card">
  <div class="row">
    <div class="kick">{title}</div>
    {#if live}<span class="kv">{rpm ?? "—"} rpm</span>{/if}
  </div>
  <CurveChart {spec} label="{title} curve" {onmove} />
  {#if explain}
    <div class="lbl">Temperature °C across, duty % up{spec.readonly ? "" : ": drag a point either way"}.{live
      ? " The ring is where the machine is right now." : ""}</div>
  {/if}
  {#if systemNote}
    <div class="lbl note">{systemNote}</div>
  {:else if builtin}
    <div class="lbl note">
      Hysteresis: steps back down only once the temperature is <b>{hysteresis} °C</b> below where it stepped up.
      {builtin} is the machine's own and can't change: right-click it to add a profile of your own.
    </div>
  {:else}
    <div><HystField value={hysteresis} min={1} max={15} onset={onhyst} /></div>
  {/if}
</div>

<style>
  .note { margin-top: var(--space-3); }
  b { color: var(--fg); font-weight: 500; }
</style>
