<!-- SPDX-License-Identifier: MIT -->
<!--
  How far below its maximum the CPU slows itself: an offset in °C, labelled
  as the machine labels it. Left to the system, the firmware's own.
-->
<script lang="ts">
  import type { CpuTempLimitSpec } from "$client";
  import Range from "../lib/controls/Range.svelte";
  import { heldText } from "./cpu";
  import OverrideSwitch from "./OverrideSwitch.svelte";
  import type { PresetDraft } from "./perf";

  let { spec, vs, held, fixed, onoverride, onset }: {
    spec: CpuTempLimitSpec; vs: PresetDraft; held: number | null; fixed: boolean;
    onoverride: (on: boolean, offset: number) => void; onset: (offset: number) => void;
  } = $props();

  const sys = $derived(vs.tempSystem);
  const v = $derived(vs.tempOffset ?? spec.min_c);
  const h = $derived(heldText({ held: sys ? null : held, want: v, show: (n: number) => `−${String(n)} °C` }));
  let moved: number | null = $state(null);
</script>

<div class="title">{spec.label}</div>
<OverrideSwitch on={!sys} label="Override" {fixed} onflip={(on: boolean) => { onoverride(on, v); }} />
{#if spec.note}<div class="lbl">{spec.note}</div>{/if}
<div class:off={sys}>
  <div class="slot">
    <div class="row"><span class="lbl">Below the maximum</span>
      <span class="kv">−{moved ?? v} °C{#if h}<span class="lbl held">{h}</span>{/if}</span></div>
    <Range value={v} min={spec.min_c} max={spec.max_c} disabled={sys || fixed} label={spec.label}
      oninput={(x: number) => { moved = x; }} onchange={(x: number) => { moved = null; onset(x); }} />
    <div class="lbl">{spec.description}</div>
  </div>
</div>

<style>
  .title { font-size: 14px; margin-top: var(--space-4); }
  .off { opacity: 0.5; }
  .slot { margin-top: var(--space-3); }
  .held { margin-left: 6px; }
</style>
