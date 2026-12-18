<!-- SPDX-License-Identifier: MIT -->
<!--
  The dock profiles: a click picks one to show, a right-click adds one from
  it, or renames or deletes one of the user's; and the way back to the one
  in force. The preset in force names which is in force.
-->
<script lang="ts">
  import Note from "../lib/controls/Note.svelte";
  import NamePrompt from "../lib/edit/NamePrompt.svelte";
  import ProfilePicker from "../lib/edit/ProfilePicker.svelte";
  import type { MenuItem, Naming, Notice, ProfileChoice } from "../lib/models";
  import { DOCK_SYSTEM } from "./dock";

  let { profiles, value, live, preset, naming, notice, onpick, menu, onname, oncancel }: {
    profiles: readonly ProfileChoice[]; value: string; live: string; preset: string | null;
    naming: Naming | null; notice: Notice | null;
    onpick: (id: string) => void; menu: (id: string) => readonly MenuItem[];
    onname: (name: string) => void; oncancel: () => void;
  } = $props();
</script>

<div class="card">
  <div class="row"><div class="kick">Dock profiles</div><span class="kv">in force: {live}</span></div>
  <ProfilePicker choices={profiles} {value} label="Dock profiles" {onpick} {menu} />
  {#if naming}<NamePrompt {naming} onok={onname} {oncancel} />{/if}
  {#if value !== live}
    <div class="back"><button class="btn btn-secondary" onclick={() => { onpick(live); }}>Show {live}, in force</button></div>
  {/if}
  <div class="lbl say">The preset in force{#if preset}, <b>{preset}</b>,{/if}
    names the dock's profile: choose it on the Performance page. Click one to see its fan and
    pump below and change them, then Save at the bottom: saving the one in force sends it to the
    dock at once. {DOCK_SYSTEM}, in blue with a dashed edge, is the dock's own and can't change. Right-click one to
    add a profile from it, or to rename or delete one of yours. One a preset uses can't be deleted.</div>
  <Note {notice} />
</div>

<style>
  .back { margin-top: var(--space-3); }
  .say { margin-top: var(--space-2); }
  b { color: var(--fg); font-weight: 500; }
</style>
