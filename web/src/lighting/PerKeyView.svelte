<!-- SPDX-License-Identifier: MIT -->
<!--
  Each key its own colour: select keys on the map (or a region at once),
  pick a paint and they take it; Apply sends every key. Escape clears the
  selection and Ctrl+A selects every key while this view is open.
-->
<script lang="ts">
  import Note from "../lib/controls/Note.svelte";
  import type { KeyClick } from "../lib/models";
  import ColorPicker from "./ColorPicker.svelte";
  import KeyboardSwitches from "./KeyboardSwitches.svelte";
  import KeyMap from "./KeyMap.svelte";
  import { SELECT_REGIONS, selectionText, shortcutOf } from "./keys";
  import Level from "./Level.svelte";
  import { KEYBOARD_BRIGHTNESS_MAX } from "./lighting";
  import type { LightingPage } from "./lighting.svelte";

  let { page, readOnly }: { page: LightingPage; readOnly: boolean } = $props();

  const kb = $derived(page.keyboard);
  const painter = $derived(page.painter);

  function pressed(e: KeyboardEvent): void {
    const typing = e.target instanceof HTMLInputElement && e.target.type === "text";
    const what = shortcutOf({ key: e.key, ctrlKey: e.ctrlKey, metaKey: e.metaKey, typing });
    if (what === "clear") painter.clear();
    if (what === "all") {
      e.preventDefault();
      painter.selectRegion("all");
    }
  }
</script>

<svelte:window onkeydown={pressed} />

<div class="split">
  <div>
    <div class="row head">
      <span class="lbl">6 × 21 keys</span>
      <span class="kv count">{selectionText(painter.selection.length)}</span>
    </div>
    <KeyMap colors={painter.colors} selection={painter.selection}
      onclick={(id: string, how: KeyClick) => { painter.click(id, how); }} />
    <div class="hint">
      <span>click select</span><span>shift+click add</span><span>alt+click row</span><span>ctrl+A all</span><span>esc clear</span>
    </div>
  </div>
  <div class="side">
    <div><ColorPicker hex={painter.paint} label="Paint colour" onpick={(hex: string) => { painter.pick(hex); }} /></div>
    <div>
      <div class="lbl region">Select region</div>
      <div class="sws">
        {#each SELECT_REGIONS as r (r)}
          <button class="btn btn-secondary small" onclick={() => { painter.selectRegion(r); }}>{r}</button>
        {/each}
      </div>
    </div>
    <Level name="Brightness" value={kb.brightness} max={KEYBOARD_BRIGHTNESS_MAX}
      onset={(v: number) => { page.editKeyboard({ brightness: v }); }} />
    <div class="sws">
      <button class="btn btn-primary" disabled={readOnly} onclick={() => { void page.applyPerKey(); }}>Apply to keyboard</button>
      <button class="btn btn-secondary" onclick={() => { painter.fillAll(); }}>Fill all</button>
      <button class="btn btn-secondary" onclick={() => { painter.clear(); }}>Clear</button>
    </div>
    <Note notice={page.notices.keyboard} />
    <KeyboardSwitches save={kb.save} correct={kb.correct}
      onsave={(on: boolean) => { page.editKeyboard({ save: on }); }}
      oncorrect={(on: boolean) => { page.editKeyboard({ correct: on }); }} />
  </div>
</div>

<style>
  .split { display: flex; gap: var(--space-6); flex-wrap: wrap; align-items: flex-start; }
  .side { flex: 1; min-width: 220px; display: flex; flex-direction: column; gap: var(--space-4); }
  .head { margin-bottom: 6px; }
  .count { font-size: 11px; color: var(--color-neutral-400); }
  .region { margin-bottom: 6px; }
  .sws { display: flex; flex-wrap: wrap; gap: 8px; }
  .small { font-size: 12px; padding: 4px 8px; }
  .hint { display: flex; gap: 12px; font-size: 11px; color: var(--color-neutral-500); margin-top: 8px; }
</style>
