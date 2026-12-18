<!-- SPDX-License-Identifier: MIT -->
<!--
  A curve to edit: temperature across, a value or named steps up the side
  (./curve.ts). A point drags either way; double-click adds a point where
  there is none, or takes away the one under it, where the owner handles
  those (`onadd`, `ondrop`). A focused point moves with the arrow keys.

  It only draws `spec` and says what the pointer did: the owner moves the
  point (pushing its neighbours) and hands back a new spec. Only the marks
  that changed are redrawn, so nothing else on the page moves under the
  pointer while a point is dragged.
-->
<script lang="ts">
  import { CHART, CURVE_T_TICKS } from "../consts";
  import type { CurveSpec } from "../models";
  import { chartX, chartY, curvePath, pointerAt, stepY, yTicks } from "./curve";

  let { spec, label, onmove, onadd, ondrop }: {
    spec: CurveSpec; label: string;
    onmove: (i: number, at: { t: number; y: number }) => void;
    onadd?: (at: { t: number; y: number }) => void;
    ondrop?: (i: number) => void;
  } = $props();

  let svg: SVGSVGElement | undefined = $state();
  let width: number = $state(CHART.width);
  let dragging: number | null = null;

  const ticks = $derived(yTicks(spec.steps));
  const path = $derived(curvePath(spec));
  // A keyboard step up the side: one named step, else 1 %.
  const nudge = $derived(spec.steps ? stepY(1, spec.steps.length) : 1);
  const plotRight = CHART.width - CHART.pad.r;
  const plotBottom = CHART.height - CHART.pad.b;

  /** The chart's point under a pointer event. */
  function at(e: MouseEvent): { t: number; y: number } {
    const rect = (svg as SVGSVGElement).getBoundingClientRect();
    return pointerAt({ rect, x: e.clientX, y: e.clientY });
  }

  function down(e: PointerEvent, i: number): void {
    if (spec.readonly) return;
    dragging = i;
    svg?.setPointerCapture(e.pointerId);
    e.preventDefault();
  }

  function move(e: PointerEvent): void {
    if (dragging !== null) onmove(dragging, at(e));
  }

  function up(e: PointerEvent): void {
    if (dragging === null) return;
    dragging = null;
    if (svg?.hasPointerCapture(e.pointerId)) svg.releasePointerCapture(e.pointerId);
  }

  /** A double-click on a point takes it away; elsewhere, adds one there. */
  function doubled(e: MouseEvent): void {
    if (spec.readonly) return;
    const i = (e.target as Element).closest("[data-i]")?.getAttribute("data-i");
    if (i !== undefined && i !== null) ondrop?.(Number(i));
    else onadd?.(at(e));
  }

  /** The arrow keys move a focused point by a degree or a step. */
  function keyed(e: KeyboardEvent, i: number): void {
    const p = spec.points[i];
    const by: Record<string, [number, number]> = {
      ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, nudge], ArrowDown: [0, -nudge],
    };
    const d = by[e.key];
    if (!p || !d || spec.readonly) return;
    e.preventDefault();
    onmove(i, { t: p.t + d[0], y: p.y + d[1] });
  }
</script>

<div class="wrap" bind:clientWidth={width}>
  <svg bind:this={svg} class:ro={spec.readonly} viewBox="0 0 {CHART.width} {CHART.height}" role="group"
    aria-label={label} style:--cs={(width || CHART.width) / CHART.width}
    onpointermove={move} onpointerup={up} onpointercancel={up} ondblclick={doubled}>
    {#if spec.floor}
      <rect x={CHART.pad.l} y={chartY(spec.floor)} width={plotRight - CHART.pad.l}
        height={plotBottom - chartY(spec.floor)} fill="var(--color-danger-tint)" />
    {/if}
    {#each ticks as tick (tick.y)}
      <line x1={CHART.pad.l} y1={chartY(tick.y)} x2={plotRight} y2={chartY(tick.y)} />
      <text x={CHART.pad.l - 5} y={chartY(tick.y) + 3} text-anchor="end">{tick.label}</text>
    {/each}
    {#each CURVE_T_TICKS as t (t)}
      <line x1={chartX(t)} y1={CHART.pad.t} x2={chartX(t)} y2={plotBottom} />
      <text x={chartX(t)} y={CHART.height - 8} text-anchor="middle">{t}</text>
    {/each}
    <path class="cline" d={path} />
    {#each spec.points as p, i (i)}
      <circle class="cpt" class:fixed={p.fixed} data-i={i} cx={chartX(p.t).toFixed(1)} cy={chartY(p.y).toFixed(1)}
        role="slider" tabindex={spec.readonly ? -1 : 0} aria-label={p.tip} aria-valuenow={Math.round(p.y)}
        aria-valuemin={0} aria-valuemax={100} aria-readonly={spec.readonly}
        onpointerdown={(e) => { down(e, i); }} onkeydown={(e) => { keyed(e, i); }}><title>{p.tip}</title></circle>
    {/each}
    {#if spec.live}
      <circle class="cnow" cx={chartX(spec.live.t).toFixed(1)} cy={chartY(spec.live.y).toFixed(1)} />
    {/if}
  </svg>
</div>

<style>
  svg {
    width: 100%; aspect-ratio: 520 / 210; height: auto; display: block; overflow: visible; touch-action: none;
  }
  /* The viewBox is fixed, which scales the marks with the window. --cs is that
     scale, so labels and points stay their real size however wide the card is. */
  text { font: 400 calc(11px / var(--cs, 1)) var(--font-mono); fill: var(--color-neutral-400); }
  line { stroke: var(--color-divider); }
  line, path, .cnow { vector-effect: non-scaling-stroke; }
  .cline { fill: none; stroke: var(--color-accent); stroke-width: 2; }
  .cpt { fill: var(--color-accent); cursor: move; r: calc(6px / var(--cs, 1)); outline: none; }
  .cpt.fixed { cursor: ns-resize; }
  .cpt:hover, .cpt:focus-visible { r: calc(8px / var(--cs, 1)); }
  .cpt:focus-visible { stroke: var(--fg); stroke-width: 2; vector-effect: non-scaling-stroke; }
  .ro .cpt { cursor: default; fill: var(--info); }
  .ro .cline { stroke: var(--info); }           /* fixed: the built-ins' blue */
  .ro .cpt:hover { r: calc(6px / var(--cs, 1)); }
  .cnow { r: calc(6px / var(--cs, 1)); fill: none; stroke: var(--color-warn); stroke-width: 2; }
</style>
