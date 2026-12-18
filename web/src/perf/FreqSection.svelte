<!-- SPDX-License-Identifier: MIT -->
<!--
  The CPU's frequency range: the highest and the lowest any core may run,
  the highest never below the lowest (the one moved pushes the other), each
  snapped to 100 MHz between the ends. What's in force shows beside a value
  that differs.
-->
<script lang="ts">
  import type { CpuFreq, CpuFreqSpec } from "$client";
  import Range from "../lib/controls/Range.svelte";
  import { FREQ_PAIR, freqWant, ghz, heldText, pushPair, snapFreq, snapRange } from "./cpu";
  import OverrideSwitch from "./OverrideSwitch.svelte";
  import type { PresetDraft } from "./perf";

  let { spec, vs, held, fixed, onoverride, onset }: {
    spec: CpuFreqSpec; vs: PresetDraft; held: CpuFreq | null; fixed: boolean;
    onoverride: (on: boolean, freq: CpuFreq) => void; onset: (freq: CpuFreq) => void;
  } = $props();

  const ROWS = [
    { id: "max", label: "Highest", desc: "The fastest any core may run. Lower runs cooler and quieter, and slower under load." },
    { id: "min", label: "Lowest", desc: "The slowest any core drops to when idle." },
  ] as const;

  const sys = $derived(vs.freqSystem);
  const want = $derived(freqWant(vs, spec));
  // While one is dragged: every value as it reads, the other pushed along.
  let live: { id: string; values: Record<string, number> } | null = $state(null);
  const snap = (value: number | undefined): number => snapFreq({ value: value ?? spec.min_mhz, min: spec.min_mhz, max: spec.max_mhz });

  function moved(id: string, v: number): Record<string, number> {
    return pushPair({ values: live?.values ?? want, pair: FREQ_PAIR, id, v });
  }
</script>

<div class="title">Frequencies</div>
<OverrideSwitch on={!sys} label="Override" {fixed} onflip={(on: boolean) => { onoverride(on, snapRange(want, spec)); }} />
<div class:off={sys}>
  {#each ROWS as r (r.id)}
    {@const h = heldText({ held: sys ? null : held?.[r.id], want: want[r.id], show: ghz })}
    <div class="slot">
      <div class="row"><span class="lbl">{r.label}</span>
        <span class="kv">{ghz(snap(live?.values[r.id] ?? want[r.id]))}{#if h}<span class="lbl held">{h}</span>{/if}</span></div>
      <Range value={live && live.id !== r.id ? live.values[r.id] ?? want[r.id] : want[r.id]} min={spec.min_mhz}
        max={spec.max_mhz} disabled={sys || fixed} label={`${r.label} frequency`}
        oninput={(v: number) => { live = { id: r.id, values: moved(r.id, v) }; }}
        onchange={(v: number) => { const values = moved(r.id, v); live = null; onset(snapRange(values, spec)); }} />
      <div class="lbl">{r.desc}</div>
    </div>
  {/each}
  <div class="lbl foot">The CPU can run {ghz(spec.min_mhz)} to {ghz(spec.max_mhz)}.
    Every boot starts at the whole range; it's set again from here.</div>
</div>

<style>
  .title { font-size: 14px; margin-top: var(--space-3); }
  .off { opacity: 0.5; }
  .slot { margin-top: var(--space-3); }
  .held { margin-left: 6px; }
  .foot { margin-top: var(--space-2); }
</style>
