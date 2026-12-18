<!-- SPDX-License-Identifier: MIT -->
<!--
  The right-click menu, at the pointer, kept inside the window. Its first
  item takes the focus; the arrow keys move it. A danger item (Delete) is
  red, and takes a second click, the first turning it to its `confirm`
  text. It closes on a click outside it, Escape, a scroll, or the window
  losing focus.
-->
<script lang="ts">
  import type { ContextMenuState } from "./menu.svelte";
  import { nextItem, placeMenu } from "./menu";

  let { menu }: { menu: ContextMenuState } = $props();

  let el: HTMLDivElement | undefined = $state();
  let place = $state({ left: 0, top: 0 });

  // Opened: moved in to fit, once its size is known, and focused.
  $effect(() => {
    const at = menu.shown;
    if (!at || !el) return;
    const r = el.getBoundingClientRect();
    place = placeMenu({ x: at.x, y: at.y, width: r.width, height: r.height, viewWidth: innerWidth, viewHeight: innerHeight });
    el.querySelector("button")?.focus();
  });

  function keyed(e: KeyboardEvent): void {
    const items = [...(el?.querySelectorAll("button") ?? [])];
    const i = nextItem({ key: e.key, i: items.indexOf(document.activeElement as HTMLButtonElement), n: items.length });
    if (i === null) return;
    e.preventDefault();
    items[i]?.focus();
  }

  function outside(e: PointerEvent): void {
    if (menu.shown && !el?.contains(e.target as Node)) menu.close();
  }

  function close(): void {
    if (menu.shown) menu.close();
  }

  function escaped(e: KeyboardEvent): void {
    if (e.key === "Escape") close();
  }
</script>

<svelte:document onpointerdown={outside} onscrollcapture={close} />
<svelte:window onblur={close} onkeydown={escaped} />

{#if menu.shown}
  <div class="menu" role="menu" tabindex="-1" bind:this={el} style:left="{place.left}px" style:top="{place.top}px"
    onkeydown={keyed}>
    {#each menu.shown.items as item, i (i)}
      <button class="item" class:danger={item.danger} role="menuitem" onclick={() => { menu.choose(i); }}>
        {menu.confirming === i ? item.confirm : item.label}
      </button>
    {/each}
  </div>
{/if}

<style>
  .menu {
    position: fixed; z-index: 50; min-width: 210px; padding: 4px; border: 1px solid var(--border);
    border-radius: var(--radius-sm); background: var(--surface-2); box-shadow: 0 10px 28px rgb(0 0 0 / 0.4);
  }
  .item {
    display: flex; align-items: center; width: 100%; height: 30px; padding: 0 10px; border: 0; border-radius: 6px;
    background: none; cursor: pointer; text-align: left; font: 400 12px var(--font-body); color: var(--muted);
  }
  .item:hover, .item:focus-visible { background: var(--surface-3); color: var(--fg); }
  .item.danger { color: var(--danger); }
</style>
