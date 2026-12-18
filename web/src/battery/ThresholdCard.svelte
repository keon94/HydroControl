<!-- SPDX-License-Identifier: MIT -->
<!--
  The charge threshold, where the system exposes one, with what measuring
  it found: the number set is not where charging stops.
-->
<script lang="ts">
  import Range from "../lib/controls/Range.svelte";

  let { threshold, readOnly, onset }: {
    threshold: number | null; readOnly: boolean; onset: (pct: number) => void;
  } = $props();

  let moved: number | null = $state(null);
</script>

<div class="card">
  <div class="row">
    <div class="kick">Charge threshold</div>
    <span class="kv">{threshold === null ? "not available" : `${String(moved ?? threshold)} %`}</span>
  </div>
  {#if threshold === null}
    <div class="lbl">This system does not expose a charge threshold.</div>
  {:else}
    <Range value={threshold} min={20} max={100} label="Charge threshold" disabled={readOnly}
      oninput={(v: number) => { moved = v; }} onchange={(v: number) => { moved = null; onset(v); }} />
    <div class="lbl">Measured: set to 60, charging stopped at <span class="kv">3.93 V</span> per cell.</div>
    <div class="lbl">
      <strong>Above roughly 75 it does nothing</strong> — charging also stops at a fixed
      <span class="kv">4.175 V</span> per cell, near a reported 77%.
    </div>
    <div class="lbl">
      The number you set will <em>not</em> match where charging stops: the EC uses its own state of charge, and the
      reported figure keeps climbing after the current reaches zero.
    </div>
  {/if}
</div>
