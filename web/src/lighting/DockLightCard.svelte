<!-- SPDX-License-Identifier: MIT -->
<!--
  The dock's light, while the dock's service runs: the system's (as the dock
  sets it on connect, nothing sent), one of its effects in a colour, or off.
  Kept by the service and sent again on every connect, so it can be set
  while the dock is away.
-->
<script lang="ts">
  import type { Dock } from "$client";
  import Note from "../lib/controls/Note.svelte";
  import Segmented from "../lib/controls/Segmented.svelte";
  import type { DockLightDraft } from "../lib/models";
  import ColorPicker from "./ColorPicker.svelte";
  import { dockLightChoices, dockLightColor } from "./lighting";
  import type { LightingPage } from "./lighting.svelte";

  let { page, dock, shown, readOnly }: {
    page: LightingPage; dock: Dock; shown: DockLightDraft; readOnly: boolean;
  } = $props();

  const color = $derived(dockLightColor(dock, shown.effect));
</script>

<div class="card">
  <div class="row">
    <div class="kick">Cooling dock</div>
    <span class="tag">Bluetooth</span>
  </div>
  <Segmented choices={dockLightChoices(dock)} value={shown.effect} wrap label="Dock light"
    onpick={(effect: string) => { page.editDockLight({ effect }); }} />
  <div class="lbl">
    <span class="tag warn">unverified</span> documented for this dock, not yet confirmed on this hardware
  </div>
  {#if color === "system"}
    <div class="lbl">Left as the dock sets it on connect; nothing is sent.</div>
  {:else if color === "own"}
    <div class="lbl">This effect runs on its own colours.</div>
  {:else if color === "pick"}
    <ColorPicker hex={shown.color} onpick={(hex: string) => { page.editDockLight({ color: hex }); }} />
  {/if}
  {#if !dock.present}
    <div class="lbl">The dock isn't connected: this is kept and sent when it connects.</div>
  {/if}
  <div>
    <button class="btn btn-primary" disabled={readOnly} onclick={() => { void page.applyDockLight(); }}>Apply to dock</button>
  </div>
  <Note notice={page.notices.dock} />
</div>

<style>
  .tag {
    display: inline-flex; align-items: center; font: 400 11px var(--font-mono);
    padding: 2px 8px; border-radius: 4px; background: var(--surface-2); color: var(--muted);
  }
  .tag.warn { background: var(--warn-soft); color: var(--warn); }
</style>
