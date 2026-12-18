<!-- SPDX-License-Identifier: MIT -->
<!--
  One list: the machine's own modes and the user's presets, a column per
  mode, its default first. A click on a preset picks it to show below; a
  right-click (or the menu key on one focused) adds a preset to the mode,
  or renames or deletes one of the user's. One per mode is active (●): a
  click on the dot makes it so, without applying it. With more than one
  cooling, the settings shown are one cooling's.
-->
<script lang="ts">
  import Note from "../lib/controls/Note.svelte";
  import Segmented from "../lib/controls/Segmented.svelte";
  import ContextMenu from "../lib/edit/ContextMenu.svelte";
  import { ContextMenuState } from "../lib/edit/menu.svelte";
  import NamePrompt from "../lib/edit/NamePrompt.svelte";
  import { coolingNow, coolView, type PerfView } from "./perf";
  import type { PerfPage } from "./perf.svelte";
  import { buttonNote, presetColumns, presetsStatus } from "./presets";

  let { page, v }: { page: PerfPage; v: PerfView } = $props();

  const kinds = $derived(v.listing.cooling.kinds);
  const coolings = $derived(kinds.map((c) => ({ id: c.id, name: `${c.name}${c.id === coolingNow(v) ? " (now)" : ""}` })));
  const opened = new ContextMenuState();

  function keyed(e: KeyboardEvent, args: { mode: string; id: string }): void {
    if (e.target !== e.currentTarget) return;
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      page.select(args.id);
    } else {
      opened.openFrom(e, () => page.menu(args.mode, args.id));
    }
  }
</script>

<div class="card">
  <div class="row"><div class="kick">Presets</div><span class="kv">{presetsStatus(v)}</span></div>
  {#if kinds.length > 1}
    <div class="row for"><span class="lbl">Settings for</span>
      <Segmented choices={coolings} value={coolView(v)} label="Settings for" onpick={(id: string) => { page.showCooling(id); }} />
    </div>
  {/if}
  <div class="pcats">
    {#each presetColumns(v) as col (col.mode.id)}
      <div class="pcat" class:on={col.on} role="group" aria-label={col.mode.name}
        oncontextmenu={(e) => { opened.openFrom(e, () => page.menu(col.mode.id, null)); }}>
        <div class="pcat-head">{col.mode.name}</div>
        {#each col.rows as r (r.id)}
          <div class="pvar" class:sel={r.sel} class:running={r.running} role="button" tabindex="0" aria-haspopup="menu"
            title={r.title} onclick={() => { page.select(r.id); }} onkeydown={(e) => { keyed(e, { mode: col.mode.id, id: r.id }); }}
            oncontextmenu={(e) => { e.stopPropagation(); opened.openFrom(e, () => page.menu(col.mode.id, r.id)); }}>
            <button class="pdot" aria-pressed={r.active} title={r.dotTitle}
              onclick={(e) => { e.stopPropagation(); void page.activate(r.id); }}>{r.active ? "●" : "○"}</button>
            <span class="pname">{r.name}</span>
            {#if r.running}<span class="run">running</span>{/if}
          </div>
        {/each}
      </div>
    {/each}
  </div>
  <ContextMenu menu={opened} />
  {#if page.edit.naming}
    <NamePrompt naming={page.edit.naming} onok={(name: string) => { void page.named(name); }}
      oncancel={() => { page.edit.naming = null; }} />
  {/if}
  <Note notice={page.edit.notice} />
  <div class="lbl more">Each mode has its default and the presets you make from it. Click one to see and change its
    settings below, then Save or Apply at the bottom. Right-click one to add a preset to its mode, or to rename or
    delete one of yours. One per mode is active (●): click a dot to choose it.</div>
  <div class="lbl more">{buttonNote(v)}</div>
  <div class="lbl more">A default leaves the CPU's frequencies and power, and the GPU's power, the fans and the cooling
    dock to the system. Your presets name a fan profile, and on the dock a dock profile, for each cooling.</div>
  {#if kinds.length > 1}
    <div class="lbl more">Each preset has settings for {kinds.map((c) => c.name).join(" and ")}. The ones in force
      follow the dock: connecting or disconnecting it puts the running preset's other settings in force.</div>
  {/if}
</div>

<style>
  .for { margin-top: var(--space-2); justify-content: flex-start; gap: 8px; }
  .more { margin-top: var(--space-2); }
  /* A column per mode: its default, then the presets made from it. A row
     picks the preset to show and edit; Apply in the bar puts it in force.
     The dot marks (and makes) the mode's active one. */
  .pcats {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 8px; margin-top: var(--space-3);
  }
  .pcat {
    display: flex; flex-direction: column; gap: 4px; padding: 6px; border-radius: var(--radius-sm);
    border: 1px solid var(--border-soft); background: var(--surface-2);
  }
  .pcat.on { border-color: var(--accent-ring); }
  .pcat-head { font-weight: 500; font-size: 13px; color: var(--fg); padding: 5px 8px; }
  .pcat.on .pcat-head { color: var(--accent-bright); }
  .pvar {
    display: flex; align-items: center; gap: 6px; padding: 4px 6px; border-radius: 6px; cursor: pointer;
    border: 1px solid transparent; font-size: 12px; color: var(--muted); min-height: 30px;
    transition: background 0.14s, color 0.14s, border-color 0.14s;
  }
  .pvar:hover { background: var(--surface-3); color: var(--fg); }
  .pvar.sel { color: var(--fg); background: var(--surface-3); border-color: var(--accent-ring); }
  .pvar.running { color: var(--fg); }
  .pname { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .pdot {
    flex: none; width: 18px; height: 18px; padding: 0; border: 0; background: none; cursor: pointer;
    font-size: 11px; line-height: 18px; color: var(--faint); border-radius: 50%;
  }
  .pdot:hover { color: var(--fg); background: var(--surface-2); }
  .pdot[aria-pressed="true"] { color: var(--accent-bright); }
  .run { flex: none; font-size: 11px; color: var(--accent-bright); padding: 0 6px; }
</style>
