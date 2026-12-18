<!-- SPDX-License-Identifier: MIT -->
<!--
  A group's override: on, the values below it override the system's; off,
  the system's, and nothing of it is written, so other software can set it.
  `fixed`: the machine's own preset, which can't change.
-->
<script lang="ts">
  import Switch from "../lib/controls/Switch.svelte";
  import { overrideNote } from "./cpu";

  let { on, label, fixed, onflip }: {
    on: boolean; label: string; fixed: boolean; onflip: (on: boolean) => void;
  } = $props();

  const note = $derived(overrideNote({ on, fixed }));
</script>

<div class="row">
  <Switch {on} {label} disabled={fixed} {onflip} />
  <div class="what">
    <div class="name">{label}</div>
    <div class="lbl small">{note}</div>
  </div>
</div>

<style>
  .row { margin-top: var(--space-2); justify-content: flex-start; }
  .what { flex: 1; line-height: 1.25; }
  .name { font-size: 13px; }
  .small { font-size: 11px; }
</style>
