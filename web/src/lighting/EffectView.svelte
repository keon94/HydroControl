<!-- SPDX-License-Identifier: MIT -->
<!--
  One of the keyboard's own effects, in one of its firmware's colour slots.
  Which effects there are, and which take a colour or a speed, is the
  daemon's: an effect is offered only the settings it acts on.
-->
<script lang="ts">
  import Note from "../lib/controls/Note.svelte";
  import Level from "./Level.svelte";
  import {
    capitalised, EFFECT_COLORS, effectChoices, effectColorName, effectTakes, KEYBOARD_BRIGHTNESS_MAX, SPEED,
  } from "./lighting";
  import type { LightingPage } from "./lighting.svelte";

  let { page, readOnly }: { page: LightingPage; readOnly: boolean } = $props();

  const kb = $derived(page.keyboard);
  const effect = $derived(page.effect);
  const takesColor = $derived(effectTakes(page.effects, { effect, setting: "color" }));
  const takesSpeed = $derived(effectTakes(page.effects, { effect, setting: "speed" }));
</script>

<div class="lbl">Colour is an 8-entry palette index, not free RGB.</div>
<div class="sws">
  {#each effectChoices(page.effects) as e (e.id)}
    <button class="btn btn-secondary small" aria-pressed={effect === e.id}
      onclick={() => { page.editKeyboard({ effect: e.id }); }}>{e.name}</button>
  {/each}
</div>
{#if takesColor}
  <div class="lbl">Effect colour</div>
  <div class="sws" role="group" aria-label="Effect colour">
    {#each EFFECT_COLORS as c, i (c.name)}
      <button class="swatch" title={c.name} aria-label={c.name} aria-pressed={kb.effectColor === i} style:background={c.swatch}
        onclick={() => { page.editKeyboard({ effectColor: i }); }}></button>
    {/each}
  </div>
  <div class="lbl">{effectColorName(kb.effectColor)}</div>
{:else if page.effects}
  <div class="lbl">{capitalised(effect)} runs on its own colours.</div>
{/if}
<Level name="Brightness" value={kb.brightness} max={KEYBOARD_BRIGHTNESS_MAX}
  onset={(v: number) => { page.editKeyboard({ brightness: v }); }} />
{#if takesSpeed}
  <Level name="Speed" value={kb.speed} min={SPEED.min} max={SPEED.max} ends={["slower", "faster"]}
    onset={(v: number) => { page.editKeyboard({ speed: v }); }} />
{:else}
  <div class="lbl">{capitalised(effect)} runs at a fixed speed.</div>
{/if}
<div class="sws">
  <button class="btn btn-primary" disabled={readOnly} onclick={() => { void page.applyEffect(); }}>Apply effect</button>
</div>
<Note notice={page.notices.keyboard} />

<style>
  .sws { display: flex; flex-wrap: wrap; gap: 8px; }
  .small { font-size: 12px; }
  .btn[aria-pressed="true"] {
    background: var(--accent-soft); color: var(--accent-bright); border-color: var(--accent-ring); box-shadow: none;
  }
  .swatch {
    width: 28px; height: 28px; border-radius: var(--radius-sm); cursor: pointer; border: 0; flex: none;
    box-shadow: inset 0 0 0 1px rgba(0, 0, 0, 0.35); outline: 0 solid transparent; outline-offset: 2px;
  }
  .swatch:hover { outline: 1px solid var(--border); }
  .swatch[aria-pressed="true"] { outline: 2px solid var(--accent); outline-offset: 2px; }
</style>
