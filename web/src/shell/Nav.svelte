<!-- SPDX-License-Identifier: MIT -->
<!-- The sidebar's sections. The cooling dock's shows only while its link runs. -->
<script lang="ts">
  import { SECTIONS } from "../lib/consts";
  import type { SectionId } from "../lib/models";
  import Icon from "../lib/controls/Icon.svelte";

  let { current = $bindable(), dockRunning }: { current: SectionId; dockRunning: boolean } = $props();

  const shown = $derived(SECTIONS.filter((s) => !s.optional || dockRunning));
</script>

<nav class="nav" aria-label="Sections">
  {#each shown as s (s.id)}
    <button class="nav-item" title={s.name} aria-current={current === s.id ? "page" : undefined}
      onclick={() => { current = s.id; }}>
      <Icon icon={s.icon} /><span class="nl">{s.name}</span>
    </button>
  {/each}
</nav>

<style>
  .nav { display: flex; flex-direction: column; gap: 2px; }
  .nav-item {
    position: relative; display: flex; align-items: center; gap: 10px; height: 36px; padding: 0 12px;
    border: 0; border-radius: var(--radius-sm); background: none; cursor: pointer; text-align: left;
    color: var(--muted); font: 500 13px var(--font-body); transition: background 0.14s, color 0.14s;
  }
  .nav-item :global(svg) { width: 16px; height: 16px; flex: none; }
  .nav-item:hover { background: var(--surface-2); color: var(--fg); }
  .nav-item[aria-current] { background: var(--surface-3); color: var(--fg); }
  .nav-item[aria-current]::before {
    content: ""; position: absolute; left: 0; top: 8px; bottom: 8px; width: 2px;
    border-radius: 1px; background: var(--accent);
  }
  @media (max-width: 940px) {
    .nav-item { justify-content: center; padding: 0; }
    .nl { display: none; }
  }
</style>
