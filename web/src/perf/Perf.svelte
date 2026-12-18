<!-- SPDX-License-Identifier: MIT -->
<!--
  Performance: the presets, a column per mode; the CPU and GPU settings of
  the one shown; the fan and dock profiles it names; and Undo, Save and
  Apply now at the foot. Nothing here writes to the machine but Apply.
-->
<script lang="ts">
  import type { Daemon } from "../lib/daemon.svelte";
  import ActionBar from "../lib/edit/ActionBar.svelte";
  import CoolingCard from "./CoolingCard.svelte";
  import CpuCard from "./CpuCard.svelte";
  import GpuPresetCard from "./GpuPresetCard.svelte";
  import { coolView, shown, type PresetDraft } from "./perf";
  import type { PerfPage } from "./perf.svelte";
  import PresetsCard from "./PresetsCard.svelte";
  import { overriddenBy, perfBar } from "./presets";

  let { daemon, page, onOpenFans, onOpenDock }: {
    daemon: Daemon; page: PerfPage;
    onOpenFans: (name: string | null, cooling: string) => void; onOpenDock: () => void;
  } = $props();

  $effect(() => page.follow());

  const v = $derived(page.view);
  const bar = $derived(v && perfBar(v));
</script>

<div class="cards">
  {#if !v}
    <div class="card">reading presets…</div>
  {:else}
    {#if v.listing.presets.length}
      <PresetsCard {page} {v} />
    {:else}
      <div class="card"><div class="kick">Presets</div>
        <div class="lbl">This machine has no performance modes to pick from.</div></div>
    {/if}
    <CpuCard {page} {v} />
    <GpuPresetCard {page} {v} />
    {#if v.listing.presets.length}
      <CoolingCard {v} dockRunning={daemon.dockRunning}
        onpick={(change: Partial<PresetDraft>) => { page.redraft(change); }}
        onopenfans={() => { onOpenFans(shown(v).fanProfile, coolView(v)); }} onopendock={onOpenDock} />
    {/if}
    {#if bar}
      <ActionBar name={bar.name} detail={bar.detail} notice={page.barNotice}
        undo={{ why: bar.undo, run: () => { page.edit.undo(); } }}
        save={{ why: bar.save, run: () => { void page.save(); } }}
        apply={{ why: bar.apply, label: "Apply now", tip: overriddenBy(v), run: () => { void page.apply(); } }} />
    {/if}
  {/if}
</div>

<style>
  .cards { display: flex; flex-direction: column; gap: 16px; }
</style>
