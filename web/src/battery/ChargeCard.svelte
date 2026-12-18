<!-- SPDX-License-Identifier: MIT -->
<!--
  The charging modes, as the machine names them, where it offers them; else
  why not, so no switch that does nothing is shown. Where a mode's limit is
  known from config/, the charge it stops at.
-->
<script lang="ts">
  import type { ChargeMode } from "$client";
  import Segmented from "../lib/controls/Segmented.svelte";
  import { chargeChoice } from "./battery";

  let { modes, current, unavailable, readOnly, onpick }: {
    modes: readonly ChargeMode[]; current: string | null; unavailable: string | null; readOnly: boolean;
    onpick: (id: string) => void;
  } = $props();

  const shown = $derived(modes.find((m) => m.id === current) ?? null);
</script>

<div class="card">
  {#if unavailable !== null}
    <div class="row"><div class="kick">Charging mode</div><span class="kv">not available</span></div>
    <div class="lbl">{unavailable}</div>
  {:else}
    <div class="kick">Charging mode</div>
    <div class="seg-row">
      <Segmented choices={modes.map(chargeChoice)} value={current} label="Charging mode" disabled={readOnly} {onpick} />
    </div>
    {#if shown?.description}<div class="lbl">{shown.description}</div>{/if}
    {#if shown?.limit_pct}
      <div class="lbl">
        Charging stops at <span class="kv">{shown.limit_pct} %</span>: the maker's figure for this machine. The firmware
        doesn't report it, so it's not measured.
      </div>
    {/if}
  {/if}
</div>

<style>
  .seg-row { display: flex; margin-top: var(--space-3); }
</style>
