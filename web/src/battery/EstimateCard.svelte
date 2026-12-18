<!-- SPDX-License-Identifier: MIT -->
<!-- How many of the EC's charge steps the battery's rate is averaged over. -->
<script lang="ts">
  import type { ChargeEstimate } from "$client";
  import Note from "../lib/controls/Note.svelte";
  import type { Notice } from "../lib/models";

  let { estimate, notice, readOnly, onset }: {
    estimate: ChargeEstimate | null; notice: Notice | null; readOnly: boolean; onset: (samples: number) => void;
  } = $props();

  /** Sends a whole number in range; anything else puts the saved one back. */
  function changed(input: HTMLInputElement): void {
    const n = input.valueAsNumber;
    if (!estimate || !Number.isInteger(n) || n < estimate.min || n > estimate.max) {
      if (estimate) input.value = String(estimate.samples);
      return;
    }
    onset(n);
  }
</script>

<div class="card">
  <div class="kick">Charge estimation</div>
  <div class="lbl">
    The EC reports the battery's charge in coarse steps, minutes apart. Each step is a sample of the rate; the rate is
    their moving average, and carries the charge between steps.
  </div>
  {#if estimate}
    <div class="row">
      <div>
        <div class="name">Charge Estimation Samples</div>
        <div class="lbl">
          How many steps the rate is averaged over. Fewer follow a change of load sooner; more are steadier.
          {estimate.min}–{estimate.max}, {estimate.default} by default.
        </div>
      </div>
      <span class="kv">
        <input type="number" class="num" min={estimate.min} max={estimate.max} step="1" value={estimate.samples}
          disabled={readOnly} aria-label="Charge Estimation Samples" onchange={(e) => { changed(e.currentTarget); }}>
        steps
      </span>
    </div>
  {:else}
    <div class="lbl">Not known yet.</div>
  {/if}
  <Note {notice} />
</div>

<style>
  .row { margin-top: var(--space-3); }
  .name { font-size: 13px; }
</style>
