<!-- SPDX-License-Identifier: MIT -->
<!--
  The named profiles of the cooling shown, System first. A click picks one
  to show; a right-click adds one from it, or renames or deletes one of the
  user's. With more than one cooling, each has its own.
-->
<script lang="ts">
  import Note from "../lib/controls/Note.svelte";
  import Segmented from "../lib/controls/Segmented.svelte";
  import NamePrompt from "../lib/edit/NamePrompt.svelte";
  import ProfilePicker from "../lib/edit/ProfilePicker.svelte";
  import type { Choice, MenuItem, Naming, Notice, ProfileChoice } from "../lib/models";

  let { coolings, cooling, coolingLabel, profiles, value, naming, notice, onpick, oncool, menu, onname, oncancel }: {
    coolings: readonly Choice[]; cooling: string; coolingLabel: string;
    profiles: readonly ProfileChoice[]; value: string | null; naming: Naming | null; notice: Notice | null;
    onpick: (id: string) => void; oncool: (id: string) => void; menu: (id: string) => readonly MenuItem[];
    onname: (name: string) => void; oncancel: () => void;
  } = $props();
</script>

<div class="card">
  <div class="row"><div class="kick">Fan profiles</div></div>
  {#if coolings.length > 1}
    <Segmented choices={coolings} value={cooling} label="Cooling" onpick={(id: string) => { if (id !== cooling) oncool(id); }} />
  {/if}
  <ProfilePicker choices={profiles} {value} label="Fan profiles" {onpick} {menu} />
  {#if naming}<NamePrompt {naming} onok={onname} {oncancel} />{/if}
  <div class="lbl">
    {coolings.length > 1 ? `${coolingLabel}'s profiles: each cooling has its own. ` : ""}Click one to see its
    curves below and change them, then Save at the bottom: saving the one in force writes it to the fans at once.
    System leaves the fans to the firmware, and the machine's own profiles are fixed: these, in blue with a dashed
    edge, can't be changed. Right-click a profile to add one from it, or to rename or delete one of yours. One a
    preset uses can't be deleted.
  </div>
  <Note {notice} />
</div>
