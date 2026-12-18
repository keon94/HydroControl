<!-- SPDX-License-Identifier: MIT -->
<!-- How often each source is read: the service's interval, for every window. -->
<script lang="ts">
  import type { Monitoring } from "$client";
  import Note from "../lib/controls/Note.svelte";
  import type { Notice } from "../lib/models";
  import { monitorRows, type MonitorSourceId } from "./settings";

  let { monitoring, notice, readOnly, onset }: {
    monitoring: Monitoring | null; notice: Notice | null; readOnly: boolean;
    onset: (args: { source: MonitorSourceId; ms: number }) => Promise<boolean>;
  } = $props();

  const rows = $derived(monitorRows(monitoring));

  /** Sends what was typed; a refusal puts the interval in force back. */
  async function changed(args: { input: HTMLInputElement; source: MonitorSourceId; was: number }): Promise<void> {
    if (!(await onset({ source: args.source, ms: Number(args.input.value) }))) args.input.value = String(args.was);
  }
</script>

<div class="card">
  <div class="kick">Monitoring update interval</div>
  <div class="lbl">How often the figures are read, for the statistics pane, the graphs and the fan charts, in every
    window.</div>
  {#each rows as { source, interval } (source.id)}
    <div class="row">
      <div>
        <div class="name">{source.name}</div>
        <div class="lbl">{source.desc} {interval.min_ms}–{interval.max_ms} ms.</div>
      </div>
      <span class="kv">
        <input type="number" class="num" min={interval.min_ms} max={interval.max_ms} step="50" value={interval.ms}
          disabled={readOnly} aria-label="{source.name} interval in milliseconds"
          onchange={(e) => { void changed({ input: e.currentTarget, source: source.id, was: interval.ms }); }}>
        ms
      </span>
    </div>
  {:else}
    <div class="lbl">Not known yet.</div>
  {/each}
  <Note {notice} />
</div>

<style>
  .name { font-size: 13px; }
  .kv { flex: none; white-space: nowrap; }
</style>
