<!-- SPDX-License-Identifier: MIT -->
<!-- An on/off switch: a button, pressed when on. -->
<script lang="ts">
  let { on, label, disabled = false, onflip }: {
    on: boolean; label: string; disabled?: boolean; onflip: (on: boolean) => void;
  } = $props();
</script>

<button class="sw" aria-pressed={on} aria-label={label} {disabled} onclick={() => { onflip(!on); }}><i></i></button>

<style>
  .sw {
    flex: none; width: 36px; height: 20px; border-radius: 10px; padding: 2px; cursor: pointer;
    background: var(--surface-3); transition: background 0.14s; border: 0;
  }
  .sw[aria-pressed="true"] { background: var(--accent); }
  i {
    display: block; width: 16px; height: 16px; border-radius: 50%; background: var(--fg);
    transition: transform 0.16s, background 0.14s;
  }
  .sw[aria-pressed="true"] i { transform: translateX(16px); background: var(--on-accent); }
  .sw:disabled { opacity: 0.45; cursor: not-allowed; }
</style>
