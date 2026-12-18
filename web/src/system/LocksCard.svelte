<!-- SPDX-License-Identifier: MIT -->
<!--
  Num and Caps Lock on the built-in keyboard: set now, and again at boot,
  resume and login; or left to the desktop.
-->
<script lang="ts">
  import Note from "../lib/controls/Note.svelte";
  import Segmented from "../lib/controls/Segmented.svelte";
  import { LOCK_KEYS } from "../lib/consts";
  import { lockPick, type LockPick } from "./system";
  import type { SystemPage } from "./system.svelte";

  let { page, readOnly }: { page: SystemPage; readOnly: boolean } = $props();

  const PICKS = [{ id: "none", name: "Leave alone" }, { id: "on", name: "On" }, { id: "off", name: "Off" }] as const;
  const locks = $derived(page.locks);
</script>

{#if locks && !locks.available}
  <div class="card"><div class="kick">Lock keys</div><div class="lbl">{locks.error ?? "keyboard not found"}</div></div>
{:else if locks}
  <div class="card">
    <div class="kick">Lock keys · built-in keyboard</div>
    <div class="lbl">Sets it now and restores it at boot, resume and every login. Leave alone lets the desktop decide.</div>
    {#each LOCK_KEYS as k (k.id)}
      {@const held = locks[k.id]}
      <div class="row">
        <div>
          <div class="name">{k.name}</div>
          <div class="lbl kv">now {held === null || held === undefined ? "unknown" : held ? "on" : "off"}</div>
        </div>
        <Segmented choices={PICKS} value={lockPick(locks.defaults, k.id)} label={k.name} disabled={readOnly}
          onpick={(v: string) => { void page.setLock(k.id, v as LockPick); }} />
      </div>
    {/each}
    <Note notice={page.notices.locks} />
  </div>
{/if}

<style>
  .name { font-size: 13px; }
  .kv { font-size: 11px; }
</style>
