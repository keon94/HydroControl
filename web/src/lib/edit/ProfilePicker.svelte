<!-- SPDX-License-Identifier: MIT -->
<!--
  The profiles to pick from, as pills that wrap: a click picks one to show;
  a right-click, or the menu key on one focused, opens `menu(id)` (Add,
  Rename, Delete). One of the machine's or the dock's own (`builtin`) is
  set apart by colour and a dashed edge, not colour alone, and its tooltip
  says it's read-only.
-->
<script lang="ts">
  import { BUILTIN_TIP } from "../consts";
  import type { MenuItem, ProfileChoice } from "../models";
  import ContextMenu from "./ContextMenu.svelte";
  import { ContextMenuState } from "./menu.svelte";

  let { choices, value, label, onpick, menu }: {
    choices: readonly ProfileChoice[]; value: string | null; label: string;
    onpick: (id: string) => void; menu: (id: string) => readonly MenuItem[];
  } = $props();

  const opened = new ContextMenuState();
</script>

<div class="seg wrap" role="group" aria-label={label}>
  {#each choices as c (c.id)}
    <button class:builtin={c.builtin} aria-pressed={value === c.id} aria-haspopup="menu"
      title={c.title ?? (c.builtin ? BUILTIN_TIP : undefined)} disabled={!!c.refused}
      onclick={() => { onpick(c.id); }}
      oncontextmenu={(e) => { opened.openFrom(e, () => menu(c.id)); }}
      onkeydown={(e) => { opened.openFrom(e, () => menu(c.id)); }}>{c.name}</button>
  {/each}
</div>
<ContextMenu menu={opened} />

<style>
  .seg { margin-top: var(--space-3); }
  /* After the selected state, which it overrides at equal specificity. */
  .seg button.builtin, .seg button.builtin:hover {
    color: var(--info); outline: 1px dashed color-mix(in oklab, var(--info) 55%, transparent); outline-offset: -1px;
  }
  .seg button.builtin[aria-pressed="true"] {
    background: var(--info-soft); color: var(--info); border-color: transparent; outline-style: solid;
  }
</style>
