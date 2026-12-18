<!-- SPDX-License-Identifier: MIT -->
<!--
  What the page has to say before anything else: it can't change anything,
  the daemon is gone, a part is broken, or the EC lost what was saved.
  Repair and Re-apply stay on the old page until the sections that write move.
-->
<script lang="ts">
  import type { Drift } from "$client";
  import type { Daemon } from "../lib/daemon.svelte";

  let { daemon }: { daemon: Daemon } = $props();

  const status = $derived(daemon.reply?.status);
  const broken = $derived((daemon.health?.checks ?? []).filter((c) => !c.ok && !c.optional));
  const drift = $derived(Object.entries(daemon.reply?.drift ?? {}));
  const readOnlyModel = $derived(status?.model.ec_writes === "none" ? status.model : null);

  /** A drifted value as text: settings can be numbers, flags or whole tables. */
  function formatValue(value: Drift["desired"]): string {
    if (value === null) return "—";
    return typeof value === "object" ? JSON.stringify(value) : String(value);
  }
</script>

{#if daemon.readOnly}
  <div class="banner warn"><div><b>Read-only.</b> Changes need the HydroControl app.</div></div>
{/if}
{#if broken.length}
  <div class="banner bad"><div>
    <b>{broken.length} thing{broken.length === 1 ? "" : "s"} not working.</b>
    {#each broken as c (c.name)}
      <div class="drift"><b>{c.name}</b> — {c.detail}{#if c.remedy}<br />{c.remedy}{/if}</div>
    {/each}
  </div></div>
{/if}
{#if daemon.offline}
  <div class="banner bad"><div>
    <b>Daemon not reachable.</b> Telemetry and controls are unavailable.
    <div class="drift">start it with <span class="kv">sudo systemctl start hydroc-server</span></div>
  </div></div>
{:else if status && !status.ec_available}
  <div class="banner warn"><div>
    <b>EC unavailable — {status.ec_error ?? ""}</b> CPU power limits cannot be read or written.
    Everything else works.
  </div></div>
{/if}
{#if readOnlyModel && !daemon.offline}
  <div class="banner warn"><div>
    <b>{readOnlyModel.name}: EC controls are read-only.</b> Power limits, fan curves and performance
    modes are shown but not written until each is verified on this model.
    {#if readOnlyModel.why}<div class="drift">{readOnlyModel.why}</div>{/if}
  </div></div>
{/if}
{#if drift.length}
  <div class="banner warn"><div>
    <b>EC reverted at power-on.</b> {drift.length} setting{drift.length > 1 ? "s" : ""} differ from your
    saved profile — the EC keeps these in volatile memory.
    <div class="drift">
      {#each drift as [name, d], i (name)}{i ? " · " : ""}{name}: <s>{formatValue(d.actual)}</s> → {formatValue(d.desired)}{/each}
    </div>
  </div></div>
{/if}

<style>
  .banner {
    display: flex; align-items: flex-start; gap: 12px; padding: 12px;
    border-radius: var(--radius); margin-bottom: 12px; font-size: 12px; line-height: 1.5;
  }
  .banner > div { flex: 1; }
  .banner b { font-weight: 600; }
  .warn { background: var(--warn-soft); box-shadow: inset 0 0 0 1px color-mix(in oklab, var(--warn) 35%, transparent); }
  .warn > div > b { color: var(--warn); }
  .bad { background: var(--danger-soft); box-shadow: inset 0 0 0 1px color-mix(in oklab, var(--danger) 40%, transparent); }
  .bad > div > b { color: var(--danger); }
  .drift { font: 400 11px var(--font-mono); color: var(--color-neutral-300); margin-top: 4px; }
  .drift s { color: var(--color-neutral-500); text-decoration: none; opacity: 0.7; }
</style>
