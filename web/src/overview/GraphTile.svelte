<!-- SPDX-License-Identifier: MIT -->
<!--
  One graph: its figure now, and its last readings drawn in the reading
  style. The drawing follows the tile's real width (bind:clientWidth), so
  text and dashes aren't stretched.
-->
<script lang="ts">
  import type { Graph, VizStyle } from "../lib/models";
  import {
    findPeak, formatFigure, listGrid, locateLast, plotBars, plotCells, plotLine, plotSpokes, scaleRadius, type Frame,
  } from "./charts";

  let { graph, readings, now, asleep, style }: {
    graph: Graph; readings: readonly number[]; now: number | null; asleep: boolean; style: VizStyle;
  } = $props();

  const HEIGHT = 170;
  let measured = $state(300);
  const frame: Frame = $derived({
    width: Math.max(120, Math.round(measured)), height: HEIGHT,
    peak: findPeak({ readings, max: graph.max, floor: graph.floor }),
  });
  const drawn = $derived(readings.length > 1);
</script>

<div class="card">
  <div class="row">
    <div class="kick">{graph.name}</div>
    <span class="kv">{asleep ? "asleep" : formatFigure(now, graph.unit)}</span>
  </div>
  <div class="plot" bind:clientWidth={measured}>
    <svg class="chart" viewBox="0 0 {frame.width} {frame.height}" aria-hidden="true">
      {#if asleep}
        <text class="lbl" x={frame.width / 2} y={frame.height / 2} text-anchor="middle">
          The GPU is asleep: not read, so as not to wake it</text>
      {:else if style === "radial"}
        {#each [0.25, 0.5, 0.75, 1] as f (f)}
          <circle cx={frame.width / 2} cy={frame.height / 2} r={scaleRadius(frame, frame.peak * f).toFixed(1)}
            fill="none" stroke="var(--surface-2)" />
        {/each}
        {#if readings.length > 2}
          <polygon points={plotSpokes(frame, readings).map((s) => `${s.x1.toFixed(1)},${s.y1.toFixed(1)}`).join(" ")}
            fill="var(--accent)" opacity="0.15" />
        {/if}
        {#each plotSpokes(frame, readings) as s, i (i)}
          <line x1={s.x0.toFixed(1)} y1={s.y0.toFixed(1)} x2={s.x1.toFixed(1)} y2={s.y1.toFixed(1)}
            stroke={s.last ? "var(--accent-bright)" : "var(--accent)"} stroke-width={s.last ? 2.1 : 1}
            stroke-linecap="round" opacity={s.opacity.toFixed(2)} />
        {/each}
      {:else}
        {#each listGrid(frame, graph.unit) as g (g.label)}
          <line class="grid" x1="0" y1={g.y.toFixed(1)} x2={frame.width} y2={g.y.toFixed(1)} />
          <text class="lbl" x="2" y={(g.y - 3).toFixed(1)}>{g.label}</text>
        {/each}
        {#if drawn && style === "bars"}
          {#each plotBars(frame, readings) as b, i (i)}
            <rect x={b.x.toFixed(1)} y={b.y.toFixed(1)} width={b.width.toFixed(1)} height={b.height.toFixed(1)}
              rx="1.5" fill={b.last ? "var(--accent-bright)" : "var(--accent)"} />
          {/each}
        {:else if drawn && style === "ramp"}
          {#each plotCells(frame, readings) as c, i (i)}
            <rect x={c.x.toFixed(1)} y="12" width={c.width.toFixed(1)} height={frame.height - 24}
              fill="var(--accent)" opacity={c.opacity.toFixed(2)} />
          {/each}
        {:else if drawn}
          {@const points = plotLine(frame, readings)}
          <polygon class="fill" points="0,{frame.height} {points} {frame.width},{frame.height}" />
          <polyline class="line" {points} />
          <circle class="end" cx={frame.width} cy={locateLast(frame, readings).toFixed(1)} r="2.6" />
        {/if}
      {/if}
    </svg>
  </div>
</div>

<style>
  .plot { width: 100%; }
  .chart { width: 100%; height: 170px; display: block; overflow: visible; }
  .fill { fill: color-mix(in oklab, var(--accent) 18%, transparent); }
  .line { fill: none; stroke: var(--accent); stroke-width: 1.6; stroke-linejoin: round; stroke-linecap: round; }
  .grid { stroke: var(--border); stroke-width: 1; }
  .end { fill: var(--color-accent-200); }
  .lbl { font: 400 11px var(--font-mono); fill: var(--faint); }
</style>
