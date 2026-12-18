<!-- SPDX-License-Identifier: MIT -->
<!-- An outline icon from consts.ts: stroked in the text colour, 24×24. -->
<script lang="ts">
  import type { Icon } from "../lib/models";

  let { icon }: { icon: Icon } = $props();
</script>

<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"
  stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
  {#each icon.paths as d (d)}<path {d} />{/each}
  {#each icon.circles ?? [] as c (`${String(c.cx)},${String(c.cy)}`)}
    <circle cx={c.cx} cy={c.cy} r={c.r} fill={c.filled ? "var(--bg)" : "none"} />
  {/each}
</svg>
