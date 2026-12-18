<!-- SPDX-License-Identifier: MIT -->
<!--
  The name Add and Rename ask for, inline where they were asked: what it's
  for, a field (focused, Enter to answer, Escape to cancel), and the buttons.
  A blank name isn't an answer.
-->
<script lang="ts">
  import type { Naming } from "../models";

  let { naming, onok, oncancel }: {
    naming: Naming; onok: (name: string) => void; oncancel: () => void;
  } = $props();

  // A new question starts from its own value, with the focus.
  let value = $derived(naming.value);
  let field: HTMLInputElement | undefined = $state();

  $effect(() => {
    if (naming.ask) field?.focus();
  });

  function answer(): void {
    const name = value.trim();
    if (name) onok(name);
  }

  function keyed(e: KeyboardEvent): void {
    if (e.key === "Enter") {
      e.preventDefault();
      answer();
    } else if (e.key === "Escape") {
      oncancel();
    }
  }
</script>

<div class="lbl ask">{naming.ask}</div>
<div class="row name">
  <input type="text" bind:this={field} {value} maxlength="40" autocomplete="off" spellcheck="false"
    placeholder="A name for it" aria-label="Name" oninput={(e) => { value = e.currentTarget.value; }} onkeydown={keyed}>
  <button class="btn btn-primary" onclick={answer}>{naming.op === "rename" ? "Rename" : "Add"}</button>
  <button class="btn btn-secondary" onclick={oncancel}>Cancel</button>
</div>

<style>
  .ask { margin-top: var(--space-3); }
  .name { margin-top: var(--space-2); gap: 8px; justify-content: flex-start; }
  input {
    flex: 1; background: var(--surface-2); color: inherit; border: 1px solid var(--border);
    border-radius: var(--radius-sm); padding: 4px 8px; font: 400 13px var(--font-mono);
  }
  input:focus { outline: 1px solid var(--accent-ring); background: var(--surface-3); }
</style>
