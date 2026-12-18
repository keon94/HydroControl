<!-- SPDX-License-Identifier: MIT -->
<!-- A part's tools, bound to the page: each change goes to the draft of the preset shown. -->
<script lang="ts">
  import type { ToolUse } from "$client";
  import { presetFixed, shown, type PerfView, type ToolPart } from "./perf";
  import type { PerfPage } from "./perf.svelte";
  import ToolSection from "./ToolSection.svelte";

  let { page, v, part }: { page: PerfPage; v: PerfView; part: ToolPart } = $props();

  const names = $derived(v.listing.tools[part] ?? []);
</script>

<ToolSection {part} tools={shown(v).tools[part]} {names} runs={page.toolRuns} fixed={presetFixed(v)}
  onadd={() => { page.addTool(part, names[0] ?? ""); }} onremove={(i: number) => { page.removeTool(part, i); }}
  onchange={(i: number, change: Partial<ToolUse>) => { page.setTool({ part, i, change }); }} />
