<!-- SPDX-License-Identifier: MIT -->
<!--
  The keyboard drawn on a quarter-unit grid, 76 columns by 10 half rows
  under a row of equal function keys, each key in its colour and the
  selected ones outlined. A click selects (`onclick`, with how).
-->
<script lang="ts">
  import type { KeyCap, KeyClick } from "../lib/models";
  import { inkOn } from "./color";
  import { clickOf, KEY_DEFAULT, KEYS, labelSize } from "./keys";

  let { colors, selection, onclick }: {
    colors: Readonly<Record<string, string>>; selection: readonly string[];
    onclick: (id: string, how: KeyClick) => void;
  } = $props();

  const top = KEYS.filter((k) => !k.grid);
  const grid = KEYS.filter((k) => k.grid);
</script>

{#snippet cap(k: KeyCap)}
  {@const bg = colors[k.id] ?? KEY_DEFAULT}
  <button class="kcell" style:grid-column={k.grid?.column} style:grid-row={k.grid?.row}
    aria-pressed={selection.includes(k.id)} aria-label={k.label || "Space"} title={k.label || "Space"}
    onclick={(e) => { onclick(k.id, clickOf(e)); }}>
    <span class="kcap" style:background={bg}>
      <span style:font-size="{labelSize(k.label)}px" style:color={inkOn(bg)}>{k.label}</span>
    </span>
  </button>
{/snippet}

<div class="kbwrap">
  <div class="krow1">{#each top as k (k.id)}{@render cap(k)}{/each}</div>
  <div class="kmain">{#each grid as k (k.id)}{@render cap(k)}{/each}</div>
</div>

<style>
  .kbwrap {
    width: 664px; padding: 9px; border-radius: var(--radius-md); background: var(--color-bg); box-shadow: var(--shadow-sm);
  }
  .krow1 { display: grid; grid-template-columns: repeat(20, 1fr); height: 30px; margin-bottom: 1px; }
  .kmain { display: grid; grid-template-columns: repeat(76, 1fr); grid-template-rows: repeat(10, 17px); }
  .kcell { padding: 1.5px; cursor: pointer; border: 0; background: none; font: inherit; min-width: 0; }
  .kcell:focus-visible { outline-offset: 0; }
  .kcap {
    height: 100%; display: grid; place-items: center; border-radius: 4px;
    box-shadow: inset 0 0 0 1px rgba(0, 0, 0, 0.35); outline: 0 solid transparent; outline-offset: 1px;
  }
  .kcell[aria-pressed="true"] .kcap { outline: 2px solid var(--color-accent-200); }
  .kcap span { font-weight: 500; line-height: 1; letter-spacing: 0.01em; }
</style>
