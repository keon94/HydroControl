<!-- SPDX-License-Identifier: MIT -->
<!--
  The panel's factory colour profile. It sits on the maker's server, looked
  up by this machine's serial number; the daemon fetches and stores it, and
  applying it is the desktop's job, so this says how.
-->
<script lang="ts">
  import Note from "../lib/controls/Note.svelte";
  import type { SystemPage } from "./system.svelte";

  let { page, readOnly }: { page: SystemPage; readOnly: boolean } = $props();

  const icc = $derived(page.icc);
</script>

{#if icc}
  {@const panel = icc.panel}
  {@const stored = icc.stored}
  <div class="card">
    <div class="row">
      <div class="kick">Factory colour profile</div>
      <span class="kv">{panel ? panel.panel_id + (panel.name ? ` · ${panel.name}` : "") : "no panel"}</span>
    </div>
    {#if !panel}
      <div class="lbl">{icc.error ?? "built-in panel not found"}</div>
    {:else if stored}
      <div class="lbl">{stored.description ?? "ICC profile"} · ICC {stored.version ?? "?"} · {stored.source ?? ""}</div>
      <div class="lbl kv small">{stored.path}</div>
      <div class="lbl">Hyprland (hyprmoncfg):</div>
      <div class="lbl kv small copy">python3 -m hydroc.cli icc apply</div>
      <div class="lbl">Monitor rule: <span class="kv copy">{icc.hyprland_rule ?? ""}</span></div>
      <div class="lbl">GNOME / KDE: import it in the colour settings.</div>
    {:else}
      <div class="lbl">Looks up this panel's factory profile by serial number over plain HTTP, exactly as the Windows app does.</div>
      <div><button class="btn btn-primary" disabled={readOnly} onclick={() => { void page.fetchIcc(); }}>Get factory profile</button></div>
    {/if}
    <Note notice={page.notices.icc} />
  </div>
{/if}

<style>
  .small { font-size: 11px; }
  .copy { user-select: all; }
</style>
