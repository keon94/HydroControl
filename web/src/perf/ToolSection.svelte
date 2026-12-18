<!-- SPDX-License-Identifier: MIT -->
<!--
  A card's first section: the tools the app lists for the part, any number
  up to MAX_TOOLS, each with the arguments the user gives, run as root in
  order before the overrides below each time the preset is put in force.
  + adds one, − removes it. A tool that failed the last time it ran, with
  these arguments, has a red mark; hovered, what the program said. None
  listed, and none added: no section.
-->
<script lang="ts">
  import type { ToolRun, ToolUse } from "$client";
  import { canAddTool, toolError, toolOptions } from "./cpu";
  import type { ToolPart } from "./perf";

  let { part, tools, names, runs, fixed, onadd, onremove, onchange }: {
    part: ToolPart; tools: readonly ToolUse[]; names: readonly string[];
    runs: Readonly<Record<string, readonly ToolRun[]>>; fixed: boolean;
    onadd: () => void; onremove: (i: number) => void; onchange: (i: number, change: Partial<ToolUse>) => void;
  } = $props();

  const name = $derived(part.toUpperCase());
</script>

{#if names.length || tools.length}
  <div class="row head">
    <div class="title">Run tools</div>
    <button class="btn btn-secondary toolbtn" title="Add a tool" aria-label={`Add a ${name} tool`}
      disabled={!canAddTool({ fixed, names, count: tools.length })} onclick={onadd}>+</button>
  </div>
  <div class="lbl small">{tools.length
    ? "Run by the service, as root, in this order, each time this preset is put in force, at boot and on waking: first, before the settings below. The arguments go to each tool as they are, never through a shell."
    : "No tools."}</div>
  {#each tools as t, i (i)}
    {@const said = toolError({ runs, part, t })}
    <div class="toolrow">
      <select aria-label={`${name} tool ${String(i + 1)}`} value={t.name}
        onchange={(e) => { onchange(i, { name: e.currentTarget.value }); }}>
        {#each toolOptions(names, t) as o (o.name)}<option value={o.name}>{o.label}</option>{/each}
      </select>
      <input type="text" maxlength="1000" spellcheck="false" autocomplete="off"
        aria-label={`${name} tool ${String(i + 1)} arguments`} placeholder="Arguments" value={t.args}
        oninput={(e) => { onchange(i, { args: e.currentTarget.value }); }}>
      {#if said !== null}<span class="toolerr" role="img" aria-label={`Failed: ${said}`} title={said}>!</span>{/if}
      <button class="btn btn-secondary toolbtn" title="Remove this tool" aria-label={`Remove ${name} tool ${String(i + 1)}`}
        onclick={() => { onremove(i); }}>−</button>
    </div>
  {/each}
{/if}

<style>
  .head { margin-top: var(--space-3); }
  .title { font-size: 14px; flex: 1; }
  .small { font-size: 11px; }
  .toolrow { display: flex; gap: 8px; margin-top: var(--space-2); }
  .toolrow select, .toolrow input {
    background: var(--surface-2); color: inherit; border: 1px solid var(--border);
    border-radius: var(--radius-sm); padding: 4px 8px; font: 400 12px var(--font-mono);
  }
  .toolrow input { flex: 1; min-width: 0; }
  /* The list a select opens is drawn by the toolkit, in its own (light) theme
     unless told otherwise: dark, with its colours set, so it's never white on white. */
  .toolrow select { color-scheme: dark; color: var(--fg); }
  .toolrow option { background: var(--surface-2); color: var(--fg); }
  .toolrow select:focus, .toolrow input:focus { outline: 1px solid var(--accent-ring); background: var(--surface-3); }
  .toolbtn { flex: none; width: 28px; height: 28px; padding: 0; font-size: 16px; }
  .toolerr {
    flex: none; align-self: center; display: inline-grid; place-items: center; width: 18px; height: 18px;
    border-radius: 50%; background: var(--danger); color: #fff; font: 700 12px/1 var(--font-body, sans-serif); cursor: help;
  }
</style>
