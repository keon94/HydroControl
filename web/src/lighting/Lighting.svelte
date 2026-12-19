<!-- SPDX-License-Identifier: MIT -->
<!--
  The lights: the keyboard, the lightbar, and the cooling dock's light while
  its service runs. `page` outlives the section (App keeps it), so what was
  picked and not yet sent is still here on coming back.
-->
<script lang="ts">
  import type { Daemon } from "../lib/daemon.svelte";
  import LightbarCard from "./LightbarCard.svelte";
  import DockLightCard from "./DockLightCard.svelte";
  import KeyboardCard from "./KeyboardCard.svelte";
  import { dockLightOffered } from "./lighting";
  import type { LightingPage } from "./lighting.svelte";

  let { daemon, page }: { daemon: Daemon; page: LightingPage } = $props();

  $effect(() => page.follow());

  const dockLight = $derived(dockLightOffered(page.dock) ? page.dockLight : null);
</script>

<div class="cards">
  <KeyboardCard {page} readOnly={daemon.readOnly} />
  <LightbarCard {page} readOnly={daemon.readOnly} />
  {#if page.dock && dockLight}
    <DockLightCard {page} dock={page.dock} shown={dockLight} readOnly={daemon.readOnly} />
  {/if}
</div>

<style>
  .cards { display: flex; flex-direction: column; gap: 16px; }
</style>
