<!-- SPDX-License-Identifier: MIT -->
<!-- How a change went, in a line: the accent when done, red when not. -->
<script lang="ts">
  import type { Notice } from "../models";

  let { notice }: { notice: Notice | null } = $props();
</script>

{#if notice}<div class="lbl note" class:bad={notice.bad} role="status">{notice.text}</div>{/if}

<style>
  .note { color: var(--accent); }
  .bad { color: var(--danger); }
</style>
