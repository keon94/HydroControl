<!-- SPDX-License-Identifier: MIT -->
<!--
  The battery's figures as they arrive: its charge against its design, the
  current and voltage now, and the charge measured moving against what the
  OS reports moved.
-->
<script lang="ts">
  import type { Telemetry } from "$client";
  import { figure, ratioOff } from "./battery";

  let { tel }: { tel: Telemetry } = $props();

  const ratio = $derived(tel.coulomb_ratio ?? null);
</script>

<div class="grid g3">
  <div class="card">
    <div class="kick">Health</div>
    <div class="row"><span class="lbl">Charge</span><span class="kv">{figure(tel.charge_now_mah)} mAh</span></div>
    <div class="row"><span class="lbl">Full</span><span class="kv">{figure(tel.charge_full_mah)} mAh</span></div>
    <div class="row"><span class="lbl">Design</span><span class="kv">{figure(tel.charge_full_design_mah)} mAh</span></div>
  </div>
  <div class="card">
    <div class="kick">Live</div>
    <div class="row"><span class="lbl">Current</span><span class="kv">{figure(tel.current_ma)} mA</span></div>
    <div class="row"><span class="lbl">Voltage</span><span class="kv">{figure(tel.volts_per_cell, 3)} V/cell</span></div>
    <div class="row"><span class="lbl">Status</span><span class="kv">{tel.status ?? "—"}</span></div>
  </div>
  <div class="card">
    <div class="kick">Measured vs reported</div>
    <div class="row"><span class="lbl">Really moved</span><span class="kv">{figure(tel.coulomb_measured_mah)} mAh</span></div>
    <div class="row"><span class="lbl">OS claims</span><span class="kv">{figure(tel.coulomb_claimed_mah)} mAh</span></div>
    <div class="row">
      <span class="lbl">Ratio</span><span class="kv" class:bad={ratioOff(ratio)}>{ratio === null ? "—" : ratio.toFixed(3)}</span>
    </div>
    <div class="lbl">Current integrated against the change in the figure the OS reports. 1.0 means they agree.</div>
  </div>
</div>

<style>
  .bad { color: var(--danger); }
</style>
