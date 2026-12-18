<!-- SPDX-License-Identifier: MIT -->
<!--
  A slider, its track filled up to the value. `oninput` follows the drag;
  `onchange` is the value let go of, the one to write.

  It never writes its own value while moved: WebKit, the app's engine,
  measures a change from the last value set from script, so a slider that
  rewrote it on input would fire no change on release. The fill follows the
  drag through `moved`, a separate figure; `value` is set only from outside.
-->
<script lang="ts">
  import { fillPercent } from "./range";

  let { value, min, max, step = 1, disabled = false, label, oninput, onchange }: {
    value: number; min: number; max: number; step?: number; disabled?: boolean; label: string;
    oninput?: (value: number) => void; onchange: (value: number) => void;
  } = $props();

  let moved: number | null = $state(null);
  const fill = $derived(fillPercent({ value: moved ?? value, min, max }));
</script>

<input type="range" {min} {max} {step} {value} {disabled} aria-label={label} style:--fill="{fill}%"
  oninput={(e) => { moved = e.currentTarget.valueAsNumber; oninput?.(moved); }}
  onchange={(e) => { const v = e.currentTarget.valueAsNumber; moved = null; onchange(v); }}>

<style>
  input {
    appearance: none; width: 100%; height: 6px; border-radius: 3px; margin: 10px 0; outline: none; cursor: pointer;
    background: linear-gradient(90deg, var(--meter) 0 var(--fill, 0%), var(--surface-2) 0);
  }
  input::-webkit-slider-thumb {
    appearance: none; width: 16px; height: 16px; border-radius: 50%; background: var(--fg);
    box-shadow: 0 0 0 2px var(--bg); cursor: pointer; transition: box-shadow 0.14s;
  }
  input::-moz-range-thumb {
    width: 16px; height: 16px; border: 0; border-radius: 50%; background: var(--fg);
    box-shadow: 0 0 0 2px var(--bg); cursor: pointer;
  }
  input:hover::-webkit-slider-thumb, input:focus-visible::-webkit-slider-thumb {
    box-shadow: 0 0 0 2px var(--bg), 0 0 0 4px var(--accent-ring);
  }
  input:focus-visible { outline: 2px solid var(--accent); outline-offset: 4px; }
  input:disabled { opacity: 0.4; cursor: not-allowed; }
</style>
