<!-- SPDX-License-Identifier: MIT -->
<!--
  The dock's Advanced settings, folded away: its Bluetooth address, pinned.
  The field is checked as it's typed -- neutral while an address is still
  being typed, red with the reason the moment it can't become one -- and
  Pin is offered only for a whole address. Unpin goes back to finding the
  dock by its name. The field keeps what's typed until a pin takes.
-->
<script lang="ts">
  import type { Dock } from "$client";
  import Note from "../lib/controls/Note.svelte";
  import type { Notice } from "../lib/models";
  import { canPin, checkAddress } from "./address";

  let { status, notice, onpin }: {
    status: Dock; notice: Notice | null; onpin: (address: string | null) => Promise<boolean>;
  } = $props();

  let typed: string | null = $state(null);
  const pinned = $derived(status.pinned ?? null);
  const text = $derived(typed ?? pinned ?? "");
  const check = $derived(checkAddress(text, pinned));

  async function pin(address: string | null): Promise<void> {
    if (await onpin(address)) typed = null;
  }
</script>

<div class="card">
  <details>
    <summary class="title">Advanced</summary>
    <div class="field">
      <label class="lbl" for="dock-address">Dock address</label>
      <div class="lbl small">The dock's Bluetooth address, as <span class="kv">XX:XX:XX:XX:XX:XX</span>.
        Pinned, the link connects to that address and no other: for when more than one dock is in range, or
        this one isn't found by its name. Empty, the dock is found by its name.</div>
      <div class="addrrow">
        <input id="dock-address" type="text" maxlength="17" spellcheck="false" autocomplete="off"
          placeholder="EB:E8:BA:43:BA:17" value={text} class:bad={check.state === "bad"}
          aria-invalid={check.state === "bad"} aria-describedby="dock-address-check"
          oninput={(e) => { typed = e.currentTarget.value; }}
          onkeydown={(e) => { if (e.key === "Enter" && canPin(check, pinned)) void pin(check.value); }}>
        <button class="btn" disabled={!canPin(check, pinned)} onclick={() => { void pin(check.value); }}>Pin</button>
        <button class="btn btn-secondary" disabled={!pinned} onclick={() => { void pin(null); }}>Unpin</button>
      </div>
      <div id="dock-address-check" class="check" class:bad={check.state === "bad"} class:ok={check.state === "ok"}
        aria-live="polite">{check.say}</div>
      <Note {notice} />
    </div>
  </details>
</div>

<style>
  .title { font-size: 14px; cursor: pointer; }
  .field { display: flex; flex-direction: column; gap: 6px; margin-top: var(--space-3); }
  .small { font-size: 11px; }
  .addrrow { display: flex; gap: 8px; align-items: center; }
  .addrrow .btn { flex: none; }
  input {
    width: 180px; background: var(--surface-2); color: inherit; border: 1px solid var(--border);
    border-radius: var(--radius-sm); padding: 4px 8px; font: 400 12px var(--font-mono); text-transform: uppercase;
  }
  input::placeholder { color: var(--color-neutral-300); opacity: 0.5; }
  input:focus { outline: 1px solid var(--accent-ring); background: var(--surface-3); }
  input.bad, input.bad:focus { border-color: var(--danger); outline-color: var(--danger); }
  .check { font: 400 11px var(--font-mono); color: var(--color-neutral-300); }
  .check.bad { color: var(--danger); }
  .check.ok { color: var(--accent-bright); }
</style>
