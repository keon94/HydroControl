<!-- SPDX-License-Identifier: MIT -->
<!--
  The dock's fill routine: the pump pulses to push air out of the loop.
  Start or Cancel, how far along it is, and a word when the dock reports
  no flow while the pump should be running.
-->
<script lang="ts">
  import type { Dock } from "$client";
  import Note from "../lib/controls/Note.svelte";
  import type { Notice } from "../lib/models";
  import { fillState } from "./dock";

  let { status, notice, onfill }: { status: Dock; notice: Notice | null; onfill: (cancel: boolean) => void } = $props();

  const fill = $derived(fillState(status));
</script>

<div class="card">
  <div class="row">
    <div>
      <div class="title">Fill &amp; bleed air</div>
      <div class="lbl">Runs the dock's fill routine: the pump pulses at full duty for about {fill.total} s,
        the fan at 50 %, to push the air out of the loop. Use it after filling the reservoir or
        reconnecting the hoses, or when the dock reports no flow. The curves take over again
        when it ends.</div>
    </div>
    {#if fill.progress}
      <button class="btn btn-secondary" onclick={() => { onfill(true); }}>Cancel</button>
    {:else}
      <button class="btn" disabled={!status.present} onclick={() => { onfill(false); }}>Start filling</button>
    {/if}
  </div>
  {#if fill.progress}<div class="lbl">Filling… <span class="kv">{fill.progress}</span></div>{/if}
  {#if !fill.progress && fill.dry}
    <div class="drift">The dock reports no coolant flow. Check the reservoir and the hoses, then fill.</div>
  {/if}
  <Note {notice} />
</div>

<style>
  .title { font-size: 14px; }
  .row > div { flex: 1; }
  .btn { flex: none; }
  .drift { font: 400 11px var(--font-mono); color: var(--color-neutral-300); margin-top: 4px; }
</style>
