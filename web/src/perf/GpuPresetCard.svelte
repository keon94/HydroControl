<!-- SPDX-License-Identifier: MIT -->
<!--
  The GPU in the preset shown: its tools, and its power where the machine
  has it, an offset on its base with its own override. What's in force
  shows beside it when it differs, in the cooling in force.
-->
<script lang="ts">
  import Range from "../lib/controls/Range.svelte";
  import { heldText } from "./cpu";
  import OverrideSwitch from "./OverrideSwitch.svelte";
  import { otherCooling, presetFixed, selected, shown, viewLabel, type PerfView } from "./perf";
  import type { PerfPage } from "./perf.svelte";
  import Tools from "./Tools.svelte";

  let { page, v }: { page: PerfPage; v: PerfView } = $props();

  const vs = $derived(shown(v));
  const fixed = $derived(presetFixed(v));
  const spec = $derived(v.power?.gpu_power.supported ? v.power.gpu_power.spec : null);
  const sys = $derived(vs.gpuSystem);
  const held = $derived(sys || otherCooling(v) ? null : v.state?.gpu_ctgp_offset);
  const h = $derived(heldText({ held, want: vs.gpuOffset, show: (n: number) => `+${String(n)} W` }));
  let moved: number | null = $state(null);
</script>

<div class="card">
  <div class="row"><div class="kick">GPU</div><span class="kv">{viewLabel(v, selected(v))}</span></div>
  <Tools {page} {v} part="gpu" />
  {#if spec}
    <div class="title">Power</div>
    <OverrideSwitch on={!sys} label="Override" {fixed}
      onflip={(on: boolean) => { page.redraft({ gpuSystem: !on, gpuOffset: vs.gpuOffset }); }} />
    <div class:off={sys}>
      <div class="row slot"><span class="lbl">Offset{spec.base_w ? ` on ${String(spec.base_w)} W` : ""}</span>
        <span class="kv">+{moved ?? vs.gpuOffset} W{#if h}<span class="lbl held">{h}</span>{/if}</span></div>
      <Range value={vs.gpuOffset} min={spec.min_w} max={spec.max_w} disabled={sys || fixed} label="GPU power offset"
        oninput={(x: number) => { moved = x; }}
        onchange={(x: number) => { moved = null; page.redraft({ gpuSystem: false, gpuOffset: x }); }} />
      {#if spec.note}<div class="lbl">{spec.note}</div>{/if}
    </div>
  {/if}
</div>

<style>
  .title { font-size: 14px; margin-top: var(--space-4); }
  .off { opacity: 0.5; }
  .slot { margin-top: var(--space-3); }
  .held { margin-left: 6px; }
</style>
