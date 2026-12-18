<!-- SPDX-License-Identifier: MIT -->
<!--
  Fan boost: both fans harder at the same temperature, a switch on top of
  the machine's own mode. Shown only where the machine has it measured: a
  switch the daemon drops would look like it works.
-->
<script lang="ts">
  import Note from "../lib/controls/Note.svelte";
  import Switch from "../lib/controls/Switch.svelte";
  import type { Notice } from "../lib/models";

  let { on, mode, notice, onflip }: {
    on: boolean; mode: string | null; notice: Notice | null; onflip: (on: boolean) => void;
  } = $props();
</script>

<div class="card">
  <div class="row" class:off={!mode}>
    <Switch {on} label="Fan boost" disabled={!mode} {onflip} />
    <div class="what">
      <div class="name">Fan boost</div>
      <div class="lbl small">{mode
        ? `Runs the fans harder at the same temperature, in ${mode}. Stays on across preset changes.`
        : "Needs one of the machine's modes in force."}</div>
    </div>
  </div>
  <Note {notice} />
</div>

<style>
  .row { justify-content: flex-start; }
  .off { opacity: 0.5; }
  .what { flex: 1; line-height: 1.25; }
  .name { font-size: 13px; }
  .small { font-size: 11px; }
</style>
