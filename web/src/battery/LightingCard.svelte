<!-- SPDX-License-Identifier: MIT -->
<!--
  The keyboard and chin bar while unplugged. The server applies the choice
  on unplug, and gives back the keyboard's level and the chin bar on AC.
-->
<script lang="ts">
  import type { BatteryLighting } from "$client";
  import Note from "../lib/controls/Note.svelte";
  import Segmented from "../lib/controls/Segmented.svelte";
  import type { Notice } from "../lib/models";
  import { described, LIGHTING_MODES, powerText } from "./battery";

  let { lighting, saverEngaged, notice, readOnly, onpick }: {
    lighting: BatteryLighting; saverEngaged: boolean; notice: Notice | null; readOnly: boolean;
    onpick: (mode: string) => void;
  } = $props();
</script>

<div class="card">
  <div class="row">
    <div class="kick">Lighting on battery</div>
    <span class="kv">{powerText(lighting.on_battery)}{lighting.applied ? ` · ${lighting.applied} now` : ""}</span>
  </div>
  <div class="seg-row">
    <Segmented choices={LIGHTING_MODES} value={lighting.mode} label="Lighting on battery" disabled={readOnly} {onpick} />
  </div>
  <div class="lbl">{described(LIGHTING_MODES, lighting.mode).desc}</div>
  {#if saverEngaged && lighting.on_battery}
    <div class="lbl">Power Saver is engaged and has the lights off; this setting takes over again when it releases.</div>
  {/if}
  {#if !lighting.watcher.running}
    <div class="lbl warn">
      The power watcher is not running — settings apply at the next unplug once openchassis-server is restarted.
    </div>
  {/if}
  {#if lighting.watcher.error}<div class="lbl bad">{lighting.watcher.error}</div>{/if}
  <Note {notice} />
</div>

<style>
  .seg-row { display: flex; margin-top: var(--space-3); }
  .warn { color: var(--warn); }
  .bad { color: var(--danger); }
</style>
