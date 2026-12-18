<!-- SPDX-License-Identifier: MIT -->
<!--
  The firmware gate, asked before anything runs: Exit, Ignore Once or
  Ignore on firmware the machine's data wasn't measured on; or that the
  device isn't supported, or couldn't be checked yet. Static, no animation,
  like every other surface here.
-->
<script lang="ts">
  import type { Daemon } from "../lib/daemon.svelte";
  import { versionsText } from "./gate";
  import { FirmwareGate, type GateChoice } from "./gate.svelte";

  let { daemon }: { daemon: Daemon } = $props();

  let dialog: HTMLDialogElement | undefined = $state();
  const gate = $derived(new FirmwareGate(daemon.client));
  const ask = $derived(gate.reply?.ask);

  $effect(() => { void gate.check(); });
  $effect(() => { gate.heard(daemon.tel.held); });
  $effect(() => {
    if (!dialog) return;
    if (gate.shut && !dialog.open) dialog.showModal();
    else if (!gate.shut && dialog.open) dialog.close();
  });

  function press(choice: GateChoice): void {
    void gate.answer(choice);
  }
</script>

<dialog class="gate" aria-labelledby="gateTitle" bind:this={dialog}>
  {#if gate.gone}
    <p>HydroControl isn't running. You can close this tab.</p>
  {:else if gate.reply?.state === "unsupported"}
    <h2 id="gateTitle">This device is not supported</h2>
    <p>{gate.reply.why || "No machine in HydroControl's data matches this one."}</p>
    <p>HydroControl won't run on it.</p>
    <div class="acts"><button class="btn btn-primary" onclick={() => { press("close"); }}>Close</button></div>
  {:else if gate.reply?.state === "unchecked"}
    <!-- Something kept the service from deciding: not a verdict on the device, so it can be asked again. -->
    <h2 id="gateTitle">HydroControl couldn't check this device</h2>
    <p>{gate.reply.why || "The service could not identify this machine."}</p>
    <p>Nothing runs until it can. If the platform driver is still loading, try again in a moment.</p>
    <div class="acts">
      <button class="btn btn-secondary" onclick={() => { press("close"); }}>Close</button>
      <button class="btn btn-primary" onclick={() => { press("retry"); }}>Try again</button>
    </div>
  {:else if gate.reply}
    <h2 id="gateTitle">Unverified firmware on this {ask?.name || "machine"}</h2>
    <p>This machine is running {versionsText(ask?.running, "unreadable")}, but HydroControl's data for it was
      measured on {versionsText(ask?.measured, "")}.</p>
    <p>Writing to it may not do what it does on measured firmware. Nothing runs until you choose.</p>
    <p><b>Ignore</b> runs HydroControl on this firmware from now on, and you take responsibility for what it
      writes. <b>Ignore Once</b> runs it until the service restarts. <b>Exit</b> closes the app and keeps the
      service held.</p>
    <p role="status">{gate.error}</p>
    <div class="acts">
      <button class="btn btn-secondary" onclick={() => { press("exit"); }}>Exit</button>
      <button class="btn btn-secondary" onclick={() => { press("ignore-once"); }}>Ignore Once</button>
      <button class="btn btn-primary" onclick={() => { press("ignore"); }}>Ignore</button>
    </div>
  {/if}
</dialog>

<style>
  .gate {
    max-width: 560px; padding: 20px 22px; border-radius: var(--radius);
    background: var(--surface); color: inherit; border: 1px solid var(--border);
  }
  .gate::backdrop { background: color-mix(in oklab, var(--bg) 80%, transparent); }
  h2 { margin: 0 0 10px; font-size: 1.05rem; }
  p { margin: 0 0 10px; line-height: 1.45; }
  .acts { display: flex; gap: 8px; justify-content: flex-end; margin-top: 16px; }
</style>
