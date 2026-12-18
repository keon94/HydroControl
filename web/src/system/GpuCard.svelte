<!-- SPDX-License-Identifier: MIT -->
<!--
  The firmware's graphics mode (the MUX). A pick is only a proposal: it is
  written once confirmed, after any risk to the desktop coming back has been
  read and acknowledged, and takes effect at the next reboot.
-->
<script lang="ts">
  import Note from "../lib/controls/Note.svelte";
  import Segmented from "../lib/controls/Segmented.svelte";
  import { gpuRisks } from "./system";
  import type { SystemPage } from "./system.svelte";

  let { page, readOnly }: { page: SystemPage; readOnly: boolean } = $props();

  const gpu = $derived(page.gpu);
  const pending = $derived(page.gpuPending);
  const target = $derived(gpu?.modes?.find((m) => m.id === pending?.id));
  const risks = $derived(gpu ? gpuRisks(gpu, pending?.id ?? null) : []);
  const choices = $derived((gpu?.modes ?? []).map((m) => ({ id: m.id, name: m.label })));
</script>

{#if gpu?.supported && !gpu.mode}
  <div class="card"><div class="kick">Graphics mode</div><div class="lbl">{gpu.error ?? "could not read the firmware variables"}</div></div>
{:else if gpu?.supported}
  <div class="card">
    <div class="row"><div class="kick">Graphics mode</div><span class="kv">{gpu.label}</span></div>
    <div class="lbl">{gpu.note}</div>
    {#if gpu.reboot_pending}
      <div class="lbl warn">A change has been written but not applied — reboot to take effect.</div>
    {/if}
    {#if gpu.writable === false}
      <div class="lbl">read-only on this model</div>
    {:else}
      <Segmented {choices} value={gpu.mode ?? null} label="Graphics mode" disabled={readOnly}
        onpick={(id: string) => { page.pickGpu(id); }} />
    {/if}
    <Note notice={page.notices.gpu} />
    {#if pending}
      <div class="card confirm">
        <div class="kick">Change to {target?.label ?? pending.id}?</div>
        <div class="lbl">{target?.note ?? ""}</div>
        <div class="lbl">Writes <b>firmware settings</b> — a power cycle will not undo it, and it takes effect at the
          <b>next reboot</b>.</div>
        {#if risks.length}
          <div class="card risks">
            <div class="kick bad">{risks.length} thing{risks.length > 1 ? "s" : ""} could stop the desktop coming back</div>
            {#each risks as r (r.name)}
              <div><div><b>{r.name}</b></div><div class="lbl">{r.detail}</div><div class="lbl">→ {r.remedy}</div></div>
            {/each}
            <div class="lbl">{gpu.recovery ?? ""}</div>
            <label class="ack">
              <input type="checkbox" checked={pending.acknowledged}
                onchange={(e) => { page.acknowledgeGpu(e.currentTarget.checked); }} />
              <span>I have read these and want to write it anyway</span>
            </label>
          </div>
        {/if}
        <div class="actions">
          <button class="btn btn-secondary" disabled={risks.length > 0 && !pending.acknowledged}
            onclick={() => { void page.confirmGpu(); }}>Write it</button>
          <button class="btn" onclick={() => { page.cancelGpu(); }}>Cancel</button>
        </div>
      </div>
    {/if}
  </div>
{/if}

<style>
  .warn { color: var(--warn); }
  .bad { color: var(--danger); }
  .confirm { box-shadow: inset 0 0 0 1px var(--warn); }
  .risks { box-shadow: inset 0 0 0 1px var(--danger); }
  .ack { display: flex; gap: 8px; align-items: flex-start; }
  .actions { display: flex; gap: 8px; }
</style>
