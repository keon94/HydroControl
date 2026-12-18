<!-- SPDX-License-Identifier: MIT -->
<!--
  One of a few: a row of buttons, the chosen one pressed. `wrap` lays them
  out as separate pills that wrap, for longer lists.
-->
<script lang="ts">
  import type { Choice } from "../models";

  let { choices, value, wrap = false, disabled = false, label, onpick }: {
    choices: readonly Choice[]; value: string | null; wrap?: boolean; disabled?: boolean;
    label: string; onpick: (id: string) => void;
  } = $props();
</script>

<div class="seg" class:wrap role="group" aria-label={label}>
  {#each choices as c (c.id)}
    <button aria-pressed={value === c.id} disabled={disabled || !!c.refused} title={c.refused ?? c.title}
      onclick={() => { onpick(c.id); }}>{c.name}</button>
  {/each}
</div>
