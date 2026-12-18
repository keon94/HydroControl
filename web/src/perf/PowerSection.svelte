<!-- SPDX-License-Identifier: MIT -->
<!--
  The CPU's power limits, labelled and ranged as the machine has them
  (/api/power). Short is never below Sustained: the one moved pushes the
  other. Left to the system, the sliders start at what the preset's mode
  holds of its own. What's in force shows beside a value that differs.
-->
<script lang="ts">
  import type { CpuPowerSpec } from "$client";
  import Range from "../lib/controls/Range.svelte";
  import { heldText, POWER_PAIR, powerWant, pushPair } from "./cpu";
  import OverrideSwitch from "./OverrideSwitch.svelte";
  import type { PresetDraft } from "./perf";

  let { spec, vs, start, held, fixed, onoverride, onset }: {
    spec: CpuPowerSpec; vs: PresetDraft; start: Readonly<Record<string, number>>;
    held: Readonly<Record<string, number>> | null; fixed: boolean;
    onoverride: (on: boolean, watts: Record<string, number>) => void; onset: (watts: Record<string, number>) => void;
  } = $props();

  const sys = $derived(vs.cpuSystem);
  const want = $derived(powerWant({ vs, spec, start }));
  // While one is dragged: every value as it reads, the other pushed along.
  let live: { id: string; values: Record<string, number> } | null = $state(null);
  const watts = (n: number): string => `${String(n)} W`;

  function moved(id: string, v: number): Record<string, number> {
    return pushPair({ values: live?.values ?? want, pair: POWER_PAIR, id, v });
  }
</script>

<div class="title">Power</div>
<OverrideSwitch on={!sys} label="Override" {fixed} onflip={(on: boolean) => { onoverride(on, want); }} />
{#if spec.note}<div class="lbl">{spec.note}</div>{/if}
<div class:off={sys}>
  {#each spec.limits as l (l.id)}
    {@const v = want[l.id] ?? l.max_w}
    {@const h = heldText({ held: sys ? null : held?.[l.id], want: v, show: watts })}
    <div class="slot">
      <div class="row"><span class="lbl">{l.label}</span>
        <span class="kv">{live?.values[l.id] ?? v} W{#if h}<span class="lbl held">{h}</span>{/if}</span></div>
      <Range value={live && live.id !== l.id ? live.values[l.id] ?? v : v} min={l.min_w} max={l.max_w}
        step={l.step_w || 1} disabled={sys || fixed} label={l.label}
        oninput={(x: number) => { live = { id: l.id, values: moved(l.id, x) }; }}
        onchange={(x: number) => { const values = moved(l.id, x); live = null; onset(values); }} />
      {#if l.description}<div class="lbl">{l.description}</div>{/if}
    </div>
  {/each}
  {#if !spec.readable}
    <div class="lbl">The CPU can't report these back, so they're set again at every apply and after every mode change.</div>
  {/if}
</div>

<style>
  .title { font-size: 14px; margin-top: var(--space-4); }
  .off { opacity: 0.5; }
  .slot { margin-top: var(--space-3); }
  .held { margin-left: 6px; }
</style>
