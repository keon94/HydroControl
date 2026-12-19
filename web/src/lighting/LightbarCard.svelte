<!-- SPDX-License-Identifier: MIT -->
<!--
  The lightbar: a mode, its brightness, its speed where it animates, and a
  colour, sent together by Apply. The bar is volatile and reports nothing
  back, so what is shown until something is changed is what the profile
  keeps, which the daemon sends again at boot and after sleep.
-->
<script lang="ts">
  import Note from "../lib/controls/Note.svelte";
  import Segmented from "../lib/controls/Segmented.svelte";
  import ColorPicker from "./ColorPicker.svelte";
  import Level from "./Level.svelte";
  import { LIGHTBAR_BRIGHTNESS_MAX, LIGHTBAR_MODES, lightbarTakes, lightMissing, lightTag, SPEED } from "./lighting";
  import type { LightingPage } from "./lighting.svelte";

  let { page, readOnly }: { page: LightingPage; readOnly: boolean } = $props();

  const lightbar = $derived(page.lightbar);
  const takes = $derived(lightbarTakes(lightbar.mode));
  const tag = $derived(lightTag(page.status, "lightbar"));
  const missing = $derived(lightMissing(page.status, "lightbar"));
</script>

<div class="card">
  <div class="row">
    <div class="kick">Lightbar</div>
    {#if tag}<span class="tag">{tag}</span>{/if}
  </div>
  {#if missing}<div class="lbl warn">{missing}</div>{/if}
  <Segmented choices={LIGHTBAR_MODES} value={lightbar.mode} wrap label="Lightbar mode"
    onpick={(mode: string) => { page.editLightbar({ mode }); }} />
  {#if !takes.color}
    <div class="lbl">This effect runs on its own colours — the swatch below has no effect on it.</div>
  {/if}
  <Level name="Brightness" value={lightbar.brightness} max={LIGHTBAR_BRIGHTNESS_MAX}
    onset={(v: number) => { page.editLightbar({ brightness: v }); }} />
  {#if takes.speed}
    <Level name="Speed" value={lightbar.speed} min={SPEED.min} max={SPEED.max} ends={["slower", "faster"]}
      onset={(v: number) => { page.editLightbar({ speed: v }); }} />
  {/if}
  <ColorPicker hex={lightbar.color} onpick={(hex: string) => { page.editLightbar({ color: hex }); }} />
  <div>
    <button class="btn btn-primary" disabled={readOnly} onclick={() => { void page.applyLightbar(); }}>Apply to lightbar</button>
  </div>
  <Note notice={page.notices.lightbar} />
</div>

<style>
  .tag {
    display: inline-flex; align-items: center; font: 400 11px var(--font-mono);
    padding: 2px 8px; border-radius: 4px; background: var(--surface-2); color: var(--muted);
  }
  .warn { color: var(--warn); }
</style>
