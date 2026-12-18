<!-- SPDX-License-Identifier: MIT -->
<!--
  What the hardware held before the profile was applied, where it differed.
  Almost nothing survives a power cycle; a setting that did is one to read
  rather than write.
-->
<script lang="ts">
  import type { ChargeMode } from "$client";
  import { settingName, settingValue } from "./system";
  import type { SystemPage } from "./system.svelte";

  let { page, chargeModes }: { page: SystemPage; chargeModes: readonly ChargeMode[] } = $props();

  const found = $derived(page.found);
  const differences = $derived(found && !found.none ? found.differences ?? [] : []);
</script>

{#if found && differences.length}
  <div class="card">
    <div class="row">
      <div class="kick">Hardware differed at {found.reason ?? "apply"}</div>
      <span class="kv">{(found.when ?? "").replace("T", " ")}</span>
    </div>
    <div class="lbl">Values read before your profile was applied.</div>
    {#each differences as d (d.setting)}
      <div class="row">
        <span>{settingName(d.setting)}</span>
        <span class="kv">had {settingValue({ setting: d.setting, value: d.found, chargeModes })}
          · wanted {settingValue({ setting: d.setting, value: d.intent, chargeModes })}</span>
      </div>
    {/each}
  </div>
{/if}
