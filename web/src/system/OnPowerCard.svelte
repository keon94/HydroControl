<!-- SPDX-License-Identifier: MIT -->
<!--
  The preset each power source puts in force: a menu per source, of the
  modes, each opening onto its default and the presets made from it. A mode
  the firmware refuses on that source is greyed, with the reason.
-->
<script lang="ts">
  import Note from "../lib/controls/Note.svelte";
  import { POWER_SOURCES } from "../lib/consts";
  import type { Daemon } from "../lib/daemon.svelte";
  import { modeRefusal } from "../lib/modes";
  import { KEEP_RUNNING, menuModes, pickName, presetOn } from "./system";
  import type { SystemPage } from "./system.svelte";

  let { daemon, page }: { daemon: Daemon; page: SystemPage } = $props();

  const listing = $derived(daemon.presets);
  const modes = $derived(menuModes(listing?.presets ?? []));
  let open: string | null = $state(null);
  let sub: string | null = $state(null);

  function pick(source: string, id: string | null): void {
    open = null;
    sub = null;
    if (listing && presetOn(listing.on_power, source) === id) return;
    void page.setOnPower(source, id);
  }

  /** A click outside an open menu closes it. */
  function closeOutside(e: MouseEvent): void {
    if (open && !(e.target instanceof Element && e.target.closest(".dd"))) open = sub = null;
  }
</script>

<svelte:window onclick={closeOutside} />

{#snippet item(source: string, id: string | null, text: string, current: string | null)}
  <button class="dditem" role="menuitemradio" aria-checked={current === id}
    onclick={() => { pick(source, id); }}><span>{text}</span><span>{current === id ? "✓" : ""}</span></button>
{/snippet}

{#if listing?.presets.length}
  <div class="card">
    <div class="kick">Presets on AC, USB-C and battery</div>
    {#each Object.entries(POWER_SOURCES) as [source, name] (source)}
      {@const current = presetOn(listing.on_power, source)}
      <div class="line">
        <span class="lbl src">{name}</span>
        <div class="dd" class:open={open === source}>
          <button class="ddbtn" aria-haspopup="menu" aria-expanded={open === source} disabled={daemon.readOnly}
            onclick={() => { open = open === source ? null : source; sub = null; }}>
            <span>{pickName({ presets: listing.presets, id: current })}</span><span aria-hidden="true">▾</span>
          </button>
          <div class="ddmenu" role="menu">
            {@render item(source, null, KEEP_RUNNING, current)}
            {#each modes as { mode, kids } (mode.id)}
              {@const refused = modeRefusal({ native: listing.native, id: mode.id, source })}
              {@const has = current === mode.id || kids.some((k) => k.id === current)}
              <div class="ddsub" class:open={sub === `${source}:${mode.id}` && !refused}>
                <button class="dditem" class:has role="menuitem" aria-haspopup="menu" disabled={!!refused}
                  title={refused || undefined} onclick={() => { sub = sub === `${source}:${mode.id}` ? null : `${source}:${mode.id}`; }}>
                  <span>{mode.name}</span><span aria-hidden="true">{has ? "✓ " : ""}›</span>
                </button>
                {#if !refused}
                  <div class="ddmenu" role="menu">
                    {@render item(source, mode.id, "Default", current)}
                    {#each kids as k (k.id)}{@render item(source, k.id, k.label, current)}{/each}
                  </div>
                {/if}
              </div>
            {/each}
          </div>
        </div>
      </div>
    {/each}
    <div class="lbl">Plugging in or unplugging puts the preset chosen here in force{listing.cooling.kinds.length > 1
      ? ", with its settings for the cooling in force" : ""}. AC is the power brick. USB-C counts only while it
      powers the machine: a USB-C supply the battery still drains with (a dock giving too little) is battery. With
      "{KEEP_RUNNING}", the preset running stays. Changes made by hand afterwards stay until the next change of source.</div>
    <Note notice={page.notices.onPower} />
  </div>
{/if}

<style>
  .line { display: flex; align-items: center; gap: 8px; }
  .src { min-width: 72px; }
  .dd { position: relative; display: inline-block; }
  .ddbtn {
    display: inline-flex; align-items: center; gap: 10px; height: 30px; padding: 0 10px; cursor: pointer;
    border: 1px solid var(--border); border-radius: var(--radius-sm); background: var(--surface-2);
    font: 400 12px var(--font-body); color: var(--fg);
  }
  .ddbtn:hover:not(:disabled) { background: var(--surface-3); }
  .ddbtn:disabled { opacity: 0.45; cursor: not-allowed; }
  .ddmenu {
    display: none; position: absolute; top: calc(100% + 4px); left: 0; z-index: 30; min-width: 210px;
    padding: 4px; border: 1px solid var(--border); border-radius: var(--radius-sm);
    background: var(--surface-2); box-shadow: 0 10px 28px rgb(0 0 0 / 0.4);
  }
  .dd.open > .ddmenu { display: block; }
  .dditem {
    display: flex; justify-content: space-between; align-items: center; gap: 16px; width: 100%;
    height: 30px; padding: 0 10px; border: 0; border-radius: 6px; background: none; cursor: pointer;
    text-align: left; font: 400 12px var(--font-body); color: var(--muted);
  }
  .dditem:hover, .dditem:focus-visible, .ddsub.open > .dditem { background: var(--surface-3); color: var(--fg); }
  .dditem[aria-checked="true"], .dditem.has { color: var(--accent-bright); }
  .dditem:disabled { opacity: 0.45; cursor: not-allowed; }
  .ddsub { position: relative; }
  .ddsub > .ddmenu { top: -5px; left: calc(100% + 4px); }
  .ddsub:hover > .ddmenu, .ddsub.open > .ddmenu { display: block; }
</style>
