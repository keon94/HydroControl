<!-- SPDX-License-Identifier: MIT -->
<!--
  The fans and the dock: the profile each follows in the cooling shown, the
  preset's to choose. The machine's own presets leave them to the system.
  "Open" shows the one chosen on its own page.
-->
<script lang="ts">
  import Segmented from "../lib/controls/Segmented.svelte";
  import { coolingFixed, coolingNote, coolingParts, dockChoices, fanChoices } from "./cooling";
  import { selected, shown, viewLabel, type PerfView } from "./perf";

  let { v, dockRunning, onpick, onopenfans, onopendock }: {
    v: PerfView; dockRunning: boolean;
    onpick: (change: { fanProfile?: string | null; dockProfile?: string | null }) => void;
    onopenfans: () => void; onopendock: () => void;
  } = $props();

  const parts = $derived(coolingParts(v));
  const vs = $derived(shown(v));
  const fixed = $derived(coolingFixed(v));
</script>

{#if parts.fans || parts.dock}
  <div class="card">
    <div class="row"><div class="kick">Cooling</div><span class="kv">{viewLabel(v, selected(v))}</span></div>
    {#if parts.fans}
      <div class="row part"><span class="title">Fans</span>
        {#if vs.fanProfile}<button class="btn btn-secondary" onclick={onopenfans}>Open</button>{/if}</div>
      <Segmented choices={fanChoices(v)} value={vs.fanProfile ?? ""} wrap disabled={fixed} label="Fan profile"
        onpick={(id: string) => { if ((vs.fanProfile ?? "") !== id) onpick({ fanProfile: id || null }); }} />
    {/if}
    {#if parts.dock}
      <div class="row part dock"><span class="title">Cooling dock</span>
        {#if dockRunning}<button class="btn btn-secondary" onclick={onopendock}>Open</button>{/if}</div>
      <Segmented choices={dockChoices(v)} value={vs.dockProfile ?? ""} wrap disabled={fixed} label="Dock profile"
        onpick={(id: string) => { if ((vs.dockProfile ?? "") !== id) onpick({ dockProfile: id || null }); }} />
    {/if}
    <div class="lbl note">{coolingNote(v)}</div>
  </div>
{/if}

<style>
  .part { margin-top: var(--space-3); }
  .dock { margin-top: var(--space-4); }
  .title { font-size: 14px; }
  .note { margin-top: var(--space-2); }
</style>
