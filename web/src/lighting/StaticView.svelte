<!-- SPDX-License-Identifier: MIT -->
<!--
  One colour on every key, any colour (not the effects' palette): the
  per-key write with every key the same.
-->
<script lang="ts">
  import Note from "../lib/controls/Note.svelte";
  import ColorPicker from "./ColorPicker.svelte";
  import KeyboardSwitches from "./KeyboardSwitches.svelte";
  import Level from "./Level.svelte";
  import { KEYBOARD_BRIGHTNESS_MAX } from "./lighting";
  import type { LightingPage } from "./lighting.svelte";

  let { page, readOnly }: { page: LightingPage; readOnly: boolean } = $props();

  const kb = $derived(page.keyboard);
</script>

<div class="split">
  <div class="wide">
    <ColorPicker hex={kb.staticColor} onpick={(hex: string) => { page.editKeyboard({ staticColor: hex }); }} />
  </div>
  <div class="side">
    <Level name="Brightness" value={kb.brightness} max={KEYBOARD_BRIGHTNESS_MAX}
      onset={(v: number) => { page.editKeyboard({ brightness: v }); }} />
    <div class="sws">
      <button class="btn btn-primary" disabled={readOnly} onclick={() => { void page.applyStatic(); }}>Apply to keyboard</button>
    </div>
    <Note notice={page.notices.keyboard} />
    <KeyboardSwitches save={kb.save} correct={kb.correct}
      onsave={(on: boolean) => { page.editKeyboard({ save: on }); }}
      oncorrect={(on: boolean) => { page.editKeyboard({ correct: on }); }} />
  </div>
</div>

<style>
  .split { display: flex; gap: var(--space-6); flex-wrap: wrap; align-items: flex-start; }
  .wide { flex: 1; min-width: 260px; }
  .side { flex: 1; min-width: 220px; display: flex; flex-direction: column; gap: var(--space-4); }
  .sws { display: flex; flex-wrap: wrap; gap: 8px; }
</style>
