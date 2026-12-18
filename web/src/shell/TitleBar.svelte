<!-- SPDX-License-Identifier: MIT -->
<!--
  The title bar: the app, the preset running, the device, the reading style
  and whether the daemon answers. It also names the window: the desktop
  window takes its title from the page's (desktop/window.py).
-->
<script lang="ts">
  import type { Snippet } from "svelte";
  import type { Daemon } from "../lib/daemon.svelte";
  import { describeRunning } from "./running";

  let { daemon, children }: { daemon: Daemon; children: Snippet } = $props();

  const running = $derived(daemon.offline ? null : describeRunning(daemon.presets));
  const device = $derived.by(() => {
    const d = daemon.reply?.status.device;
    return [d?.model, d?.ec_firmware && `EC ${d.ec_firmware}`, d?.kernel].filter(Boolean).join(" · ");
  });
</script>

<svelte:head>
  <title>{running ? `HydroControl (${running} running)` : "HydroControl"}</title>
</svelte:head>

<header class="titlebar">
  <div class="brand">
    <svg class="logo" viewBox="0 0 24 24" aria-hidden="true">
      <path fill="currentColor" d="M12 2c3.8 4.6 7.5 8.3 7.5 12.5a7.5 7.5 0 0 1-15 0C4.5 10.3 8.2 6.6 12 2z" />
    </svg>
    <span class="name">HydroControl</span>
    {#if running}<span class="running">({running} running)</span>{/if}
    <span class="device">{device}</span>
  </div>
  {@render children()}
  <div class="status">
    <span class="chip" class:live={!daemon.offline} class:bad={daemon.offline}>
      <span class="dot"></span>{daemon.offline ? "daemon offline" : "daemon running"}
    </span>
  </div>
</header>

<style>
  .titlebar {
    flex: none; display: flex; align-items: center; gap: 12px; height: 48px; padding: 0 16px;
    background: var(--surface); border-bottom: 1px solid var(--border-soft);
  }
  .brand { display: flex; align-items: center; gap: 8px; min-width: 0; }
  .logo { width: 16px; height: 16px; flex: none; color: var(--accent); }
  .name { font-weight: 500; font-size: 13px; white-space: nowrap; }
  .running { font-size: 13px; color: var(--accent); white-space: nowrap; margin-left: 6px; }
  .device {
    font-family: var(--font-mono); font-size: 11px; color: var(--faint);
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .status { display: flex; align-items: center; gap: 8px; flex: none; }
  .chip {
    display: inline-flex; align-items: center; gap: 8px; height: 24px; padding: 0 8px;
    border-radius: var(--radius-sm); font-family: var(--font-mono); font-size: 11px; white-space: nowrap;
    border: 1px solid var(--border); color: var(--muted);
  }
  .dot { width: 6px; height: 6px; border-radius: 50%; flex: none; }
  .chip.live { color: var(--fg); }
  .chip.live .dot { background: var(--accent); }
  .chip.bad { color: var(--danger); border-color: color-mix(in oklab, var(--danger) 40%, transparent); }
  .chip.bad .dot { background: var(--danger); }
  @media (max-width: 720px) { .device { display: none; } }
</style>
