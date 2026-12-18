<!-- SPDX-License-Identifier: MIT -->
<!--
  The Overview: the three big readings in the chosen style, the graphs, the
  fans, and a summary of what's in force.
-->
<script lang="ts">
  import { POWER_SOURCES, PWM_MAX, READINGS } from "../lib/consts";
  import type { Daemon } from "../lib/daemon.svelte";
  import { readFigure, type VizStyle } from "../lib/models";
  import type { Prefs } from "../lib/prefs.svelte";
  import { describeRunning } from "../shell/running";
  import { clampUnit } from "./gauges";

  import BarGauge from "./BarGauge.svelte";
  import Dial from "./Dial.svelte";
  import GraphsCard from "./GraphsCard.svelte";
  import Radial from "./Radial.svelte";
  import Ramp from "./Ramp.svelte";

  let { daemon, prefs }: { daemon: Daemon; prefs: Prefs } = $props();

  // A component is a value: the style picks which one draws each reading.
  const GAUGES = { gauge: Dial, bars: BarGauge, ramp: Ramp, radial: Radial } as const satisfies Record<VizStyle, unknown>;
  const Gauge = $derived(GAUGES[prefs.viz]);

  const FANS = [
    { label: "Fan 1 · CPU", rpm: "fan1_rpm", duty: "pwm1" },
    { label: "Fan 2 · GPU", rpm: "fan2_rpm", duty: "pwm2" },
  ] as const;

  const reply = $derived(daemon.reply);
  const chargeMode = $derived.by(() => {
    if (!reply?.status.machine.capabilities["charge_modes"]) return null;
    const id = reply.state.charge_profile;
    return reply.status.charge_modes.find((m) => m.id === id)?.label ?? id ?? "—";
  });
  const power = $derived(POWER_SOURCES[daemon.tel.power_source ?? ""] ?? "—");

  /** A fan's duty as a share of the bar. */
  function sizeDuty(key: string): string {
    const duty = readFigure(daemon.tel, key);
    return `${String(duty === null ? 0 : clampUnit(duty / PWM_MAX) * 100)}%`;
  }
</script>

<div class="grid g3">
  {#each READINGS as r (r.id)}
    {#key prefs.viz}
      <div class="card reading"><Gauge reading={r} value={readFigure(daemon.tel, r.id)} /></div>
    {/key}
  {/each}
</div>

<GraphsCard {daemon} {prefs} />

<div class="grid g2 foot">
  <div class="card">
    <div class="kick">Cooling</div>
    {#each FANS as f (f.rpm)}
      <div class="row"><span class="lbl">{f.label}</span>
        <span class="kv">{readFigure(daemon.tel, f.rpm) ?? "—"} rpm</span></div>
      <div class="bar"><i style:width={sizeDuty(f.duty)}></i></div>
    {/each}
  </div>
  <div class="card">
    <div class="kick">In force</div>
    <div class="row"><span class="lbl">Preset</span><span class="kv">{describeRunning(daemon.presets) ?? "—"}</span></div>
    {#if chargeMode}
      <div class="row"><span class="lbl">Charging</span><span class="kv">{chargeMode}</span></div>
    {/if}
    <div class="row"><span class="lbl">Power</span><span class="kv">{power}</span></div>
  </div>
</div>

<style>
  .reading { align-items: center; justify-content: center; animation: pop 0.3s var(--ease); }
  @keyframes pop { from { opacity: 0; transform: translateY(4px); } to { opacity: 1; transform: none; } }
  .foot { margin-top: var(--space-4); }
  .bar { height: 6px; border-radius: 3px; background: var(--surface-2); overflow: hidden; }
  .bar i { display: block; height: 100%; background: var(--meter); border-radius: 3px; transition: width 0.4s var(--ease); }
</style>
