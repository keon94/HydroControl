<!-- SPDX-License-Identifier: MIT -->
<!--
  How a keyboard write is sent: kept in the keyboard's flash or not, and
  through this panel's white balance or as picked. Both on by default:
  measured on the hardware, a corrected white reads visibly less pink.
-->
<script lang="ts">
  import Switch from "../lib/controls/Switch.svelte";

  let { save, correct, onsave, oncorrect }: {
    save: boolean; correct: boolean; onsave: (on: boolean) => void; oncorrect: (on: boolean) => void;
  } = $props();
</script>

<div class="card switches">
  <div class="row">
    <Switch on={save} label="Save to keyboard" onflip={onsave} />
    <div class="what">
      <div class="name">Save to keyboard</div>
      <div class="lbl">Writes the keyboard's onboard flash — survives power loss</div>
    </div>
  </div>
  <div class="row">
    <Switch on={correct} label="White balance" onflip={oncorrect} />
    <div class="what">
      <div class="name">White balance</div>
      <div class="lbl">Corrects white and orange only for this panel; other colours are sent as picked</div>
    </div>
  </div>
</div>

<style>
  .switches { padding: var(--space-3); gap: var(--space-3); }
  .what { flex: 1; line-height: 1.25; }
  .name { font-size: 13px; }
  .what .lbl { font-size: 11px; }
</style>
