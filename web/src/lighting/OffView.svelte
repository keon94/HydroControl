<!-- SPDX-License-Identifier: MIT -->
<!-- Every key dark, until another lighting is picked here. -->
<script lang="ts">
  import Note from "../lib/controls/Note.svelte";
  import type { LightingPage } from "./lighting.svelte";

  let { page, readOnly }: { page: LightingPage; readOnly: boolean } = $props();
</script>

<div class="lbl">Every key dark. It stays off on battery and after sleep until you pick another lighting here.</div>
<div>
  <button class="btn btn-primary" disabled={readOnly} onclick={() => { void page.turnOff(); }}>Turn the keyboard off</button>
</div>
<Note notice={page.notices.keyboard} />
