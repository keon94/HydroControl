<!-- SPDX-License-Identifier: MIT -->
<!-- The sidebar's foot: whether the daemon and what it drives are working. -->
<script lang="ts">
  import type { Daemon } from "../lib/daemon.svelte";

  let { daemon }: { daemon: Daemon } = $props();

  const parts = $derived.by(() => {
    const s = daemon.reply?.status;
    return [
      { name: "driver", ok: !!s?.driver_loaded },
      { name: "hwmon", ok: !!s?.hwmon },
      { name: "EC", ok: !!s?.ec_available },
    ];
  });
  const failing = $derived(daemon.health && !daemon.health.ok ? daemon.health.failed : 0);
  const bad = $derived(daemon.offline || parts.some((p) => !p.ok) || failing > 0);
  const word = $derived(daemon.offline ? "offline" : bad ? "degraded" : "running");
</script>

<div class="health">
  <div class="row" title={daemon.offline ? "daemon offline" : bad ? "a check is failing" : "all checks ok"}>
    <span class="led" class:bad></span><span class="name">openchassis-server</span>
    <span class="st" class:bad>{word}</span>
  </div>
  <div class="hl">
    {#each parts as p, i (p.name)}{i ? " · " : ""}<span class:bad={!p.ok}>{p.name} {p.ok ? "ok" : "down"}</span>{/each}
    {#if failing}<br />{failing} check{failing === 1 ? "" : "s"} failing — see the banner{/if}
  </div>
</div>

<style>
  .health {
    margin-top: auto; padding: 12px; border-radius: var(--radius-sm);
    background: var(--surface); box-shadow: 0 0 0 1px var(--border-soft); font-size: 11px;
  }
  .row { display: flex; align-items: center; gap: 8px; }
  .led { width: 6px; height: 6px; border-radius: 50%; flex: none; background: var(--accent); }
  .led.bad { background: var(--danger); }
  .name { font-family: var(--font-mono); font-size: 11px; }
  .st { margin-left: auto; font-size: 11px; color: var(--muted); }
  .hl { margin-top: 4px; font-family: var(--font-mono); font-size: 11px; line-height: 1.5; color: var(--faint); }
  .bad { color: var(--danger); }
  @media (max-width: 940px) {
    .health { display: flex; justify-content: center; padding: 12px 0; }
    .name, .st, .hl { display: none; }
  }
</style>
