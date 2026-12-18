<!-- SPDX-License-Identifier: MIT -->
<!--
  The chin bar: a mode, its brightness, its speed where it animates, and a
  colour, sent together by Apply. The bar is volatile and reports nothing
  back, so what is shown until something is changed is what the profile
  keeps, which the daemon sends again at boot and after sleep.
-->
<script lang="ts">
  import Note from "../lib/controls/Note.svelte";
  import Segmented from "../lib/controls/Segmented.svelte";
  import ColorPicker from "./ColorPicker.svelte";
  import Level from "./Level.svelte";
  import { CHIN_BRIGHTNESS_MAX, CHIN_MODES, chinTakes, lightMissing, lightTag, SPEED } from "./lighting";
  import type { LightingPage } from "./lighting.svelte";

  let { page, readOnly }: { page: LightingPage; readOnly: boolean } = $props();

  const chin = $derived(page.chin);
  const takes = $derived(chinTakes(chin.mode));
  const tag = $derived(lightTag(page.status, "chinbar"));
  const missing = $derived(lightMissing(page.status, "chinbar"));
</script>

<div class="card">
  <div class="row">
    <div class="kick">Chin bar</div>
    {#if tag}<span class="tag">{tag}</span>{/if}
  </div>
  {#if missing}<div class="lbl warn">{missing}</div>{/if}
  <Segmented choices={CHIN_MODES} value={chin.mode} wrap label="Chin bar mode"
    onpick={(mode: string) => { page.editChin({ mode }); }} />
  {#if !takes.color}
    <div class="lbl">This effect runs on its own colours — the swatch below has no effect on it.</div>
  {/if}
  <Level name="Brightness" value={chin.brightness} max={CHIN_BRIGHTNESS_MAX}
    onset={(v: number) => { page.editChin({ brightness: v }); }} />
  {#if takes.speed}
    <Level name="Speed" value={chin.speed} min={SPEED.min} max={SPEED.max} ends={["slower", "faster"]}
      onset={(v: number) => { page.editChin({ speed: v }); }} />
  {/if}
  <ColorPicker hex={chin.color} onpick={(hex: string) => { page.editChin({ color: hex }); }} />
  <div>
    <button class="btn btn-primary" disabled={readOnly} onclick={() => { void page.applyChin(); }}>Apply to chin bar</button>
  </div>
  <Note notice={page.notices.chin} />
</div>

<style>
  .tag {
    display: inline-flex; align-items: center; font: 400 11px var(--font-mono);
    padding: 2px 8px; border-radius: 4px; background: var(--surface-2); color: var(--muted);
  }
  .warn { color: var(--warn); }
</style>
