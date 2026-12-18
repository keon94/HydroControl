<!-- SPDX-License-Identifier: MIT -->
<!--
  A colour, as the lights take it: three channel sliders and the hex typed.
  Each change is picked as it happens (`onpick`); nothing is sent from here.

  Neither field rewrites itself while used. A slider being dragged keeps the
  values it started from (`held`): WebKit, the app's engine, measures a change
  from the last value set from script. The hex field keeps what is being
  typed until it loses focus, so a half-typed colour isn't put back under the
  caret.
-->
<script lang="ts">
  import { CHANNELS, hexToRgb, parseHex, rgbToHex, withChannel, type Rgb } from "./color";

  let { hex, label = "Colour", onpick }: { hex: string; label?: string; onpick: (hex: string) => void } = $props();

  const rgb = $derived(hexToRgb(hex));
  let held: Rgb | null = $state(null);
  let typing: string | null = $state(null);
  const shown = $derived(held ?? rgb);

  function moved(index: number, value: number): void {
    held ??= rgb;
    onpick(rgbToHex(withChannel(rgb, { index, value })));
  }
</script>

<div class="pick">
  <div class="row">
    <span class="lbl">{label}</span>
    <span class="kv"><span class="pv" style:background={hex}></span>{hex}</span>
  </div>
  {#each CHANNELS as c, i (c.id)}
    <div class="pickrow">
      <span class="lbl">{c.name}</span>
      <input type="range" class="ch {c.id}" min="0" max="255" value={shown[i]} aria-label="{label} {c.name}"
        oninput={(e) => { moved(i, e.currentTarget.valueAsNumber); }} onchange={() => { held = null; }}>
      <span class="val">{rgb[i]}</span>
    </div>
  {/each}
  <div class="row">
    <span class="lbl">Hex</span>
    <input type="text" class="hexin" value={typing ?? hex} maxlength="7" spellcheck="false" aria-label="{label} hex"
      onfocus={() => { typing = hex; }} onblur={() => { typing = null; }}
      oninput={(e) => { const h = parseHex(e.currentTarget.value); if (h) onpick(h); }}>
  </div>
</div>

<style>
  .pick { display: flex; flex-direction: column; gap: 8px; margin-top: 8px; }
  .pickrow { display: flex; align-items: center; gap: 8px; }
  .pickrow .lbl { width: 12px; flex: none; }
  .val {
    font-family: var(--font-mono); font-size: 11px; width: 30px; text-align: right;
    color: var(--color-neutral-300); flex: none;
  }
  .pv {
    display: inline-block; width: 32px; height: 16px; border-radius: 4px; vertical-align: -4px;
    box-shadow: inset 0 0 0 1px rgba(0, 0, 0, 0.4); margin-right: 8px;
  }
  .hexin {
    width: 88px; background: var(--surface-2); color: inherit; border: 1px solid var(--border);
    border-radius: var(--radius-sm); padding: 4px 8px; font: 400 12px var(--font-mono); text-transform: uppercase;
  }
  .hexin:focus { outline: 1px solid var(--accent-ring); background: var(--surface-3); }
  /* The channel's own track, tinted so the axis being dragged is obvious. */
  .ch {
    flex: 1; appearance: none; height: 6px; border-radius: 3px; margin: 10px 0; outline: none; cursor: pointer;
  }
  .ch.r { background: linear-gradient(90deg, #000, #ff3b30); }
  .ch.g { background: linear-gradient(90deg, #000, #3bff6b); }
  .ch.b { background: linear-gradient(90deg, #000, #3e7bfa); }
  .ch::-webkit-slider-thumb {
    appearance: none; width: 16px; height: 16px; border-radius: 50%; background: var(--fg);
    box-shadow: 0 0 0 2px var(--bg); cursor: pointer; transition: box-shadow 0.14s;
  }
  .ch::-moz-range-thumb {
    width: 16px; height: 16px; border: 0; border-radius: 50%; background: var(--fg);
    box-shadow: 0 0 0 2px var(--bg); cursor: pointer;
  }
  .ch:hover::-webkit-slider-thumb, .ch:focus-visible::-webkit-slider-thumb {
    box-shadow: 0 0 0 2px var(--bg), 0 0 0 4px var(--accent-ring);
  }
  .ch:focus-visible { outline: 2px solid var(--accent); outline-offset: 4px; }
</style>
