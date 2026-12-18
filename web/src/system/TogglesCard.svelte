<!-- SPDX-License-Identifier: MIT -->
<!--
  The machine's own on/off settings, as its driver names them. Turning one
  on turns off those the driver won't have on with it, in the same write.
-->
<script lang="ts">
  import type { ToggleInfo } from "$client";
  import Switch from "../lib/controls/Switch.svelte";
  import type { Daemon } from "../lib/daemon.svelte";
  import { toggleSettings } from "./system";

  let { daemon }: { daemon: Daemon } = $props();

  const toggles = $derived(daemon.reply?.status.toggles ?? []);
  const now = $derived(daemon.reply?.state.toggles ?? {});

  /** The labels of the toggles `t` can't be on with. */
  function excludedNames(t: ToggleInfo): string {
    return t.excludes.map((x) => toggles.find((o) => o.id === x)?.label ?? x).join(", ");
  }
</script>

{#if toggles.length}
  <div class="card">
    {#each toggles as t (t.id)}
      <div class="row">
        <div>
          <div class="name">{t.label}</div>
          <div class="lbl">{t.description} {#if t.excludes.length}Not with {excludedNames(t)}.{/if}</div>
        </div>
        <Switch on={!!now[t.id]} label={t.label} disabled={daemon.readOnly}
          onflip={(on: boolean) => { void daemon.applier.apply({ toggles: toggleSettings({ toggle: t, on }) }); }} />
      </div>
    {/each}
  </div>
{/if}

<style>
  .name { font-size: 13px; }
</style>
