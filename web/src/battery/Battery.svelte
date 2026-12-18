<!-- SPDX-License-Identifier: MIT -->
<!--
  The battery: Power Saver, the lights on battery, how it charges, and what
  its cells are doing now, measured against what the OS reports.
-->
<script lang="ts">
  import type { Daemon } from "../lib/daemon.svelte";
  import { fabricationText } from "./battery";
  import { BatteryPage } from "./battery.svelte";
  import ChargeCard from "./ChargeCard.svelte";
  import EstimateCard from "./EstimateCard.svelte";
  import FiguresCards from "./FiguresCards.svelte";
  import LightingCard from "./LightingCard.svelte";
  import SaverCard from "./SaverCard.svelte";
  import ThresholdCard from "./ThresholdCard.svelte";
  import VoltsCard from "./VoltsCard.svelte";

  let { daemon }: { daemon: Daemon } = $props();

  const page = $derived(new BatteryPage(daemon));
  $effect(() => page.follow());

  const status = $derived(daemon.reply?.status ?? null);
  const chargeUnavailable = $derived(status && !status.machine.capabilities["charge_modes"]
    ? status.machine.unavailable["charge_modes"] ?? "This machine has no charging modes."
    : null);
  const fabricating = $derived(fabricationText(daemon.tel));
</script>

<div class="cards">
  {#if fabricating}<div class="lbl seam" role="status">{fabricating}</div>{/if}
  {#if page.saver}
    <SaverCard saver={page.saver} notice={page.notices.saver} readOnly={daemon.readOnly}
      onpick={(mode: string) => { void page.setSaver(mode); }} />
  {/if}
  {#if page.lighting}
    <LightingCard lighting={page.lighting} saverEngaged={!!page.saver?.active} notice={page.notices.lighting}
      readOnly={daemon.readOnly} onpick={(mode: string) => { void page.setLighting(mode); }} />
  {/if}
  {#if status}
    <ChargeCard modes={status.charge_modes} current={daemon.reply?.state.charge_profile ?? null}
      unavailable={chargeUnavailable} readOnly={daemon.readOnly}
      onpick={(id: string) => { void page.applyCharge({ charge_profile: id }); }} />
    <ThresholdCard threshold={daemon.reply?.state.charge_threshold ?? null} readOnly={daemon.readOnly}
      onset={(pct: number) => { void page.applyCharge({ charge_threshold: pct }); }} />
  {/if}
  <VoltsCard tel={daemon.tel} />
  <FiguresCards tel={daemon.tel} />
  <EstimateCard estimate={daemon.reply?.charge_estimate ?? null} notice={page.notices.estimate}
    readOnly={daemon.readOnly} onset={(n: number) => { void page.setSamples(n); }} />
</div>

<style>
  .cards { display: flex; flex-direction: column; gap: 16px; }
  .seam { color: var(--warn); font-family: var(--font-mono); }
</style>
