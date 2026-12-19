<!-- SPDX-License-Identifier: MIT -->
<!--
  Power Saver: its mode, whether it's engaged, and what stands in its way --
  an RTX something holds awake, a panel at a high refresh rate (left to the
  desktop's display settings, which would fight it), a lever that failed, or
  the watcher not running.
-->
<script lang="ts">
  import type { PowerSaver } from "$client";
  import Note from "../lib/controls/Note.svelte";
  import Segmented from "../lib/controls/Segmented.svelte";
  import type { Notice } from "../lib/models";
  import { awakeFor, described, powerText, rtxWhy, SAVER_MODES } from "./battery";

  let { saver, notice, readOnly, onpick }: {
    saver: PowerSaver; notice: Notice | null; readOnly: boolean; onpick: (mode: string) => void;
  } = $props();

  const rtx = $derived(saver.rtx);
  const awake = $derived(saver.active && rtx.state === "active");
  const hz = $derived(saver.panel_hz ?? null);
  const hzHigh = $derived(saver.active && hz !== null && hz > saver.panel_hz_target + 1);
  const errors = $derived(saver.last?.errors ?? []);
</script>

<div class="card">
  <div class="row">
    <div class="kick">Power Saver</div>
    <span class="kv">{powerText(saver.on_battery)} · {saver.active ? "engaged" : "not engaged"}</span>
  </div>
  <div class="seg-row">
    <Segmented choices={SAVER_MODES} value={saver.mode} label="Power Saver" disabled={readOnly} {onpick} />
  </div>
  <div class="lbl">
    {described(SAVER_MODES, saver.mode).desc} While engaged: audio, Wi-Fi and PCI power saving, the
    power-saver platform profile, lights off, and brightness capped at {saver.brightness_cap_pct}% — never
    raised. Everything is given back on release, except brightness or a profile you changed yourself.
  </div>
  {#if awake}
    <div class="lbl warn">
      The RTX is awake{typeof rtx.awake_s === "number" ? ` (${awakeFor(rtx.awake_s)})` : ""} — on battery that costs more
      than everything above together. {rtxWhy(rtx)}
    </div>
  {/if}
  {#if hzHigh}
    <div class="lbl warn">
      The panel is at {hz} Hz. Power Saver leaves refresh rate to the desktop's display settings — switching to
      {saver.panel_hz_target} Hz there saves more.
    </div>
  {/if}
  {#if errors.length}<div class="lbl bad">{errors.join(" · ")}</div>{/if}
  {#if !saver.watcher.running}
    <div class="lbl warn">The power watcher is not running — Power Saver applies once openchassis-server is restarted.</div>
  {/if}
  {#if saver.watcher.error}<div class="lbl bad">{saver.watcher.error}</div>{/if}
  <Note {notice} />
</div>

<style>
  .seg-row { display: flex; margin-top: var(--space-3); }
  .warn { color: var(--warn); }
  .bad { color: var(--danger); }
</style>
