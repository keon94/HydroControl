<!-- SPDX-License-Identifier: MIT -->
<!--
  Undo, Save and Apply for what a page edits, at the foot of the window
  while the page scrolls. Each is shown only where the page has it; one that
  can't be used now is disabled, its reason the tooltip (with what it does,
  `tip`, after it). The status says what's shown: `name` · `detail`.
-->
<script lang="ts">
  import { ACTION_ICONS } from "../consts";
  import Icon from "../controls/Icon.svelte";
  import type { BarAction, Notice } from "../models";

  let { name, detail, notice = null, undo, save, apply }: {
    name: string; detail: string; notice?: Notice | null;
    undo?: BarAction; save?: BarAction; apply?: BarAction;
  } = $props();

  const actions = $derived([
    { id: "undo", label: "Undo", primary: false, act: undo },
    { id: "save", label: "Save", primary: false, act: save },
    { id: "apply", label: "Apply", primary: true, act: apply },
  ] as const);
</script>

<div class="actbar" role="toolbar" aria-label="Changes">
  <span class="stat"><b>{name}</b> · {detail}
    {#if notice}<span class="msg" class:bad={notice.bad} role="status">{notice.text}</span>{/if}</span>
  {#each actions as a (a.id)}
    {#if a.act}
      <button class="btn" class:btn-primary={a.primary} class:btn-secondary={!a.primary} disabled={!!a.act.why}
        title={[a.act.why, a.act.tip].filter(Boolean).join("\n\n") || undefined}
        onclick={() => { a.act?.run(); }}><Icon icon={ACTION_ICONS[a.id]} />{a.act.label ?? a.label}</button>
    {/if}
  {/each}
</div>

<style>
  .actbar {
    position: sticky; bottom: 12px; z-index: 20; display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
    margin-top: var(--space-4); padding: 10px 14px; border: 1px solid var(--border); border-radius: var(--radius);
    background: var(--surface); box-shadow: 0 -6px 24px rgb(0 0 0 / 0.35);
  }
  .stat { flex: 1; min-width: 220px; font-size: 12px; color: var(--muted); }
  .stat b { color: var(--fg); font-weight: 500; }
  .msg { font-size: 12px; color: var(--accent); }
  .msg.bad { color: var(--danger); }
  .actbar :global(svg) { width: 15px; height: 15px; }
</style>
