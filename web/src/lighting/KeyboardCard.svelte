<!-- SPDX-License-Identifier: MIT -->
<!--
  The keyboard's lighting, one view at a time: a colour on every key, one of
  its effects, a colour per key, or off. The tag says what drives it, as the
  daemon finds it; where it isn't there, why.
-->
<script lang="ts">
  import Segmented from "../lib/controls/Segmented.svelte";
  import EffectView from "./EffectView.svelte";
  import { KEYBOARD_TABS, keyboardTab, lightMissing, lightTag } from "./lighting";
  import type { LightingPage } from "./lighting.svelte";
  import OffView from "./OffView.svelte";
  import PerKeyView from "./PerKeyView.svelte";
  import StaticView from "./StaticView.svelte";

  let { page, readOnly }: { page: LightingPage; readOnly: boolean } = $props();

  const VIEWS = { static: StaticView, effect: EffectView, perkey: PerKeyView, off: OffView } as const;
  const View = $derived(VIEWS[page.tab]);
  const tag = $derived(lightTag(page.status, "keyboard"));
  const missing = $derived(lightMissing(page.status, "keyboard"));
</script>

<div class="card">
  <div class="row">
    <div class="kick">Keyboard RGB</div>
    {#if tag}<span class="tag">{tag}</span>{/if}
  </div>
  {#if missing}<div class="lbl warn">{missing}</div>{/if}
  <Segmented choices={KEYBOARD_TABS} value={page.tab} label="Keyboard lighting"
    onpick={(id: string) => { page.show(keyboardTab(id)); }} />
  <View {page} {readOnly} />
</div>

<style>
  .tag {
    display: inline-flex; align-items: center; font: 400 11px var(--font-mono);
    padding: 2px 8px; border-radius: 4px; background: var(--surface-2); color: var(--muted);
  }
  .warn { color: var(--warn); }
</style>
