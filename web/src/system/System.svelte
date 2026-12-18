<!-- SPDX-License-Identifier: MIT -->
<!--
  The machine's own switches, the presets each power source puts in force,
  the lock keys, the factory colour profile, what boot found, and the GPU's
  firmware mode.
-->
<script lang="ts">
  import type { Daemon } from "../lib/daemon.svelte";
  import FoundCard from "./FoundCard.svelte";
  import GpuCard from "./GpuCard.svelte";
  import IccCard from "./IccCard.svelte";
  import LocksCard from "./LocksCard.svelte";
  import OnPowerCard from "./OnPowerCard.svelte";
  import { SystemPage } from "./system.svelte";
  import TogglesCard from "./TogglesCard.svelte";

  let { daemon }: { daemon: Daemon } = $props();

  const page = $derived(new SystemPage(daemon));
  $effect(() => page.follow());
</script>

<div class="cards">
  <TogglesCard {daemon} />
  <OnPowerCard {daemon} {page} />
  <LocksCard {page} readOnly={daemon.readOnly} />
  <IccCard {page} readOnly={daemon.readOnly} />
  <FoundCard {page} chargeModes={daemon.reply?.status.charge_modes ?? []} />
  <GpuCard {page} readOnly={daemon.readOnly} />
</div>

<style>
  .cards { display: flex; flex-direction: column; gap: 16px; }
</style>
