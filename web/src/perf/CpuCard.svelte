<!-- SPDX-License-Identifier: MIT -->
<!--
  The CPU in the preset shown: its tools, then its frequency range, power
  limits and temperature limit, each a section with its own override, shown
  only where the machine has it. What's in force shows beside a value that
  differs, in the cooling in force. Labels, ranges and notes are the
  machine's, from /api/power.
-->
<script lang="ts">
  import type { CpuFreq } from "$client";
  import FreqSection from "./FreqSection.svelte";
  import { baseCpuPower, otherCooling, presetFixed, selected, shown, viewLabel, type PerfView } from "./perf";
  import type { PerfPage } from "./perf.svelte";
  import PowerSection from "./PowerSection.svelte";
  import TempSection from "./TempSection.svelte";
  import Tools from "./Tools.svelte";

  let { page, v }: { page: PerfPage; v: PerfView } = $props();

  const vs = $derived(shown(v));
  const fixed = $derived(presetFixed(v));
  // What the hardware holds: only in the cooling in force.
  const now = $derived(otherCooling(v) ? null : v.state);
  const freq = $derived(v.power?.cpu_freq.supported ? v.power.cpu_freq.spec : null);
  const watts = $derived(v.power?.cpu_power.supported ? v.power.cpu_power.spec : null);
  const temp = $derived(v.power?.cpu_temp_limit.supported ? v.power.cpu_temp_limit.spec : null);
</script>

<div class="card">
  <div class="row"><div class="kick">CPU</div><span class="kv">{viewLabel(v, selected(v))}</span></div>
  <Tools {page} {v} part="cpu" />
  {#if freq}
    <FreqSection spec={freq} {vs} held={now?.cpu_freq_mhz ?? null} {fixed}
      onoverride={(on: boolean, f: CpuFreq) => { page.redraft({ freqSystem: !on, freq: f }); }}
      onset={(f: CpuFreq) => { page.redraft({ freqSystem: false, freq: f }); }} />
  {/if}
  {#if watts}
    <PowerSection spec={watts} {vs} start={baseCpuPower(v, vs.base)} held={now?.cpu_power_w ?? null} {fixed}
      onoverride={(on: boolean, w: Record<string, number>) => { page.redraft({ cpuSystem: !on, cpuPower: w }); }}
      onset={(w: Record<string, number>) => { page.redraft({ cpuSystem: false, cpuPower: w }); }} />
  {/if}
  {#if temp}
    <TempSection spec={temp} {vs} held={now?.cpu_temp_offset_c ?? null} {fixed}
      onoverride={(on: boolean, n: number) => { page.redraft({ tempSystem: !on, tempOffset: n }); }}
      onset={(n: number) => { page.redraft({ tempSystem: false, tempOffset: n }); }} />
  {/if}
</div>

