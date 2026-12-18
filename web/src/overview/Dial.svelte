<!-- SPDX-License-Identifier: MIT -->
<!-- A reading as a 270° dial with ticks, its figure in the middle. -->
<script lang="ts">
  import type { Reading } from "../lib/models";
  import { DIAL_R, clampUnit, colorInk, colorReading, formatReading, listDialTicks, locateDial, pathDial } from "./gauges";

  let { reading, value }: { reading: Reading; value: number | null } = $props();

  const ticks = listDialTicks();
  const arc = pathDial(DIAL_R);
  const zero = locateDial(DIAL_R + 15, 0);
  const full = locateDial(DIAL_R + 15, 1);
  const fraction = $derived(value === null ? 0 : clampUnit(value / reading.max));
  const color = $derived(colorReading(reading, value));
  const end = $derived(locateDial(DIAL_R, fraction));
</script>

<div class="gauge">
  <svg width="150" height="128" viewBox="-72 -68 144 126" aria-hidden="true">
    <path d={arc} fill="none" stroke="var(--surface-2)" stroke-width="7" stroke-linecap="round" />
    {#each ticks as t, i (i)}
      <line x1={t.from.x.toFixed(1)} y1={t.from.y.toFixed(1)} x2={t.to.x.toFixed(1)} y2={t.to.y.toFixed(1)}
        stroke="var(--surface-3)" stroke-width={t.major ? 1.4 : 0.7} opacity={t.major ? 0.85 : 0.42} />
    {/each}
    <path d={arc} fill="none" stroke-width="7" stroke-linecap="round" pathLength="270"
      stroke={color} stroke-dasharray="{(fraction * 270).toFixed(1)} 270" />
    <circle r="8.5" opacity="0.22" cx={end.x.toFixed(1)} cy={end.y.toFixed(1)} fill={color} />
    <circle r="3.2" cx={end.x.toFixed(1)} cy={end.y.toFixed(1)} fill={color} />
    <text x={zero.x.toFixed(1)} y={(zero.y + 3).toFixed(1)} class="scale">0</text>
    <text x={full.x.toFixed(1)} y={(full.y + 3).toFixed(1)} class="scale">{reading.max}</text>
    <text class="value" x="0" y="-4" fill={colorInk(color)}>{formatReading(value)}</text>
    <text class="unit" x="0" y="13">{reading.unit}</text>
  </svg>
  <div class="g-label">{reading.label}</div>
</div>

<style>
  .gauge { display: flex; flex-direction: column; align-items: center; gap: 4px; }
  svg { display: block; }
  path, circle, text { transition: stroke-dasharray 0.4s var(--ease), stroke 0.3s, fill 0.3s; }
  text { font-family: var(--font-mono); text-anchor: middle; }
  .scale { fill: var(--faint); font-size: 10px; }
  .value { font-size: 34px; font-weight: 500; letter-spacing: -0.02em; }
  .unit { fill: var(--faint); font-size: 11px; }
</style>
