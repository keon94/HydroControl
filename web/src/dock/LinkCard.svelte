<!-- SPDX-License-Identifier: MIT -->
<!--
  The dock's link: connected (to where, for how long, and its flow meter),
  held off, or not connected; Connect or Disconnect, which talk to the
  dock; and why the link or the temperature failed, when they did.
-->
<script lang="ts">
  import type { Dock } from "$client";
  import Note from "../lib/controls/Note.svelte";
  import type { Notice } from "../lib/models";
  import { flowTag, uptimeText } from "./dock";

  let { status, notice, onconnect, ondisconnect }: {
    status: Dock; notice: Notice | null; onconnect: () => void; ondisconnect: () => void;
  } = $props();

  const up = $derived(!!status.present);
  const flow = $derived(flowTag(status));
</script>

<div class="card">
  <div class="row">
    <div>
      <div class="title">LPP cooling dock</div>
      <div class="lbl">External liquid cooler over Bluetooth LE — not the laptop's EC.
        {#if up}
          Connected to <span class="kv">{status.address ?? "?"}</span>{uptimeText(status)}{#if flow}&#32;·&#32;<span class="tag" class:warn={flow.warn} class:accent={!flow.warn}>{flow.text}</span>{/if}
        {:else if status.held}
          <span class="tag">disconnected · the machine is on air</span>
        {:else}
          <span class="tag warn">not connected</span>
        {/if}
      </div>
    </div>
    {#if up}
      <button class="btn btn-secondary" onclick={ondisconnect}>Disconnect</button>
    {:else}
      <button class="btn" onclick={onconnect}>Connect</button>
    {/if}
  </div>
  <Note {notice} />
  {#if !up && !status.held && status.last_error}<div class="drift">{status.last_error}</div>{/if}
  {#if status.temp_error && (status.fan_curve || status.pump_curve)}<div class="drift">{status.temp_error}</div>{/if}
</div>

<style>
  .title { font-size: 14px; }
  .tag {
    display: inline-flex; align-items: center; font: 400 11px var(--font-mono);
    padding: 2px 8px; border-radius: 4px; background: var(--surface-2); color: var(--muted);
  }
  .tag.warn { background: var(--warn-soft); color: var(--warn); }
  .tag.accent { background: var(--accent-soft); color: var(--accent-bright); }
  .drift { font: 400 11px var(--font-mono); color: var(--color-neutral-300); margin-top: 4px; }
</style>
