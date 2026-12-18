<!-- SPDX-License-Identifier: MIT -->
<!--
  The server's log, live, right of the content (Settings → Show logs): a
  search that marks what it finds, the lines kept at the newest unless the
  reader scrolled back, and a left edge that drags the pane's width. Every
  line is text, never markup: a log line carries whatever a device or a
  path happened to say.
-->
<script lang="ts">
  import { untrack } from "svelte";
  import type { Prefs } from "../lib/prefs.svelte";
  import { atEnd, clampLogWidth, countText, highlight, lineParts, matchesLine, widthStep } from "./logs";
  import type { LogFeed } from "./logs.svelte";

  let { feed, prefs, side }: { feed: LogFeed; prefs: Prefs; side: number } = $props();

  /** How long typing pauses before the search runs. */
  const SEARCH_WAIT_MS = 120;

  let pane: HTMLElement | undefined = $state();
  let box: HTMLDivElement | undefined = $state();
  // The feed outlives the pane: shown again, it is still searched for what it was.
  let typed = $state(untrack(() => feed.query));
  let searching: ReturnType<typeof setTimeout> | undefined;
  let drag: { x0: number; w0: number } | null = $state(null);
  let dragged: number | null = $state(null);

  const width = $derived(dragged ?? prefs.logWidth);
  const shown = $derived(feed.lines.filter((l) => matchesLine(l, feed.query)));

  $effect(() => {
    feed.open();
    return () => { feed.close(); };
  });
  // The newest line in view while following: run again after lines came, a search, or a new width.
  $effect(() => {
    // eslint-disable-next-line @typescript-eslint/no-meaningless-void-operator -- read, so the effect follows them
    void [shown, width];
    if (box && feed.follow) box.scrollTop = box.scrollHeight;
  });
  $effect(() => {
    document.body.classList.toggle("resizing", drag !== null);
  });

  function clamp(w: number): number {
    return clampLogWidth({ width: w, viewport: window.innerWidth, side });
  }

  function typedSearch(): void {
    clearTimeout(searching);
    searching = setTimeout(() => { feed.search(typed.trim()); }, SEARCH_WAIT_MS);
  }

  function clearSearch(e: KeyboardEvent): void {
    if (e.key !== "Escape" || !typed) return;
    clearTimeout(searching);
    typed = "";
    feed.search("");
  }

  function scrolled(): void {
    if (!box) return;
    if (atEnd(box)) feed.toEnd();
    else feed.away();
  }

  function startDrag(e: PointerEvent & { currentTarget: HTMLElement }): void {
    if (e.button !== 0 || !pane) return;
    e.preventDefault();
    e.currentTarget.setPointerCapture(e.pointerId);
    drag = { x0: e.clientX, w0: pane.getBoundingClientRect().width };
  }

  function moveDrag(e: PointerEvent): void {
    // The edge is on the left: dragging left widens.
    if (drag) dragged = clamp(drag.w0 + (drag.x0 - e.clientX));
  }

  function endDrag(): void {
    if (!drag) return;
    drag = null;
    if (dragged !== null) prefs.setLogWidth(dragged);
    dragged = null;
  }

  function stepWidth(e: KeyboardEvent): void {
    const step = widthStep(e.key);
    if (step === null || !pane) return;
    e.preventDefault();
    prefs.setLogWidth(clamp(pane.getBoundingClientRect().width + step));
  }
</script>

{#snippet marked(text: string)}
  {#each highlight(text, feed.query) as piece, i (i)}{#if piece.hit}<mark>{piece.text}</mark>{:else}{piece.text}{/if}{/each}
{/snippet}

<aside class="logs" aria-label="Logs" bind:this={pane} style:width={width === null ? null : `${String(width)}px`}>
  <!-- A focusable separator is ARIA's resizer: it takes the drag and the arrow keys. -->
  <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
  <div class="logsz" class:drag={drag !== null} role="separator" aria-orientation="vertical" tabindex="0"
    aria-label="Resize the log pane" aria-valuenow={width ?? undefined} title="Drag to resize · double-click to reset"
    onpointerdown={startDrag} onpointermove={moveDrag} onpointerup={endDrag} onpointercancel={endDrag}
    ondblclick={() => { prefs.setLogWidth(null); }} onkeydown={stepWidth}></div>
  <div class="logs-hd">
    <h3>Logs</h3>
    <input type="search" class="logq" placeholder="Search…" spellcheck="false" autocomplete="off"
      aria-label="Search the logs" bind:value={typed} oninput={typedSearch} onkeydown={clearSearch}>
    <button class="logx" title="Hide logs" aria-label="Hide logs" onclick={() => { prefs.setShowLogs(false); }}>✕</button>
  </div>
  <div class="logs-st">{countText({ lines: feed.lines, query: feed.query, status: feed.status })}</div>
  <!-- Focusable so the keys scroll it; what the reader does there decides following. -->
  <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
  <div class="loglines" role="log" tabindex="0" bind:this={box} onscroll={scrolled}
    onwheel={(e) => { if (e.deltaY < 0) feed.away(); }}
    onkeydown={(e) => { if (["ArrowUp", "PageUp", "Home"].includes(e.key)) feed.away(); }}
    onpointerdown={(e) => { if (box && e.offsetX > box.clientWidth) feed.away(); }}>
    {#each shown as line (line.k)}
      {#if line.marker}
        <div class="ll mark">{line.msg}</div>
      {:else}
        {@const p = lineParts(line)}
        <div class="ll {line.level}"><span class="t">{p.time}</span> {#if p.level}<span class="v">{p.level}</span> {/if}<span
          class="n">{@render marked(p.name)}</span> <span class="m">{@render marked(line.msg)}</span></div>
      {/if}
    {/each}
  </div>
  {#if feed.unseen}<button class="lognew" onclick={() => { feed.toEnd(); }}>Latest ↓</button>{/if}
</aside>

<style>
  /* Its width: a default here, or what the edge was dragged to (inline, kept).
     min-width wins over max-width, so a narrow window squeezes the content
     to 360 px before the pane goes below 260. */
  .logs {
    flex: none; width: clamp(320px, 34vw, 560px); min-width: 260px; max-width: calc(100vw - 600px);
    display: flex; flex-direction: column; min-height: 0;
    position: relative; border-left: 1px solid var(--border-soft);
    background: color-mix(in oklab, var(--surface) 40%, transparent);
  }
  .logs-hd { flex: none; display: flex; align-items: center; gap: 8px; padding: 12px 12px 8px; }
  .logs-hd h3 { margin: 0; font: 500 13px var(--font-body); }
  .logq {
    flex: 1; min-width: 0; background: var(--surface-2); color: inherit; border: 1px solid var(--border);
    border-radius: var(--radius-sm); padding: 4px 8px; font: 400 12px var(--font-mono);
  }
  .logq:focus { outline: 1px solid var(--accent-ring); background: var(--surface-3); }
  .logx {
    flex: none; width: 24px; height: 24px; border: 0; border-radius: var(--radius-sm); background: none;
    color: var(--muted); cursor: pointer; font-size: 14px; line-height: 1;
  }
  .logx:hover { background: var(--surface-2); color: var(--fg); }
  .logs-st { flex: none; min-height: 16px; padding: 0 12px 6px; font: 400 11px var(--font-mono); color: var(--faint); }
  .loglines {
    flex: 1; min-height: 0; overflow-y: auto; overscroll-behavior: contain; padding: 0 12px 12px;
    font: 400 11px/1.5 var(--font-mono); scrollbar-width: thin; scrollbar-color: var(--surface-3) transparent;
  }
  .loglines:focus { outline: 0; }
  .loglines::-webkit-scrollbar { width: 8px; }
  .loglines::-webkit-scrollbar-thumb { background: var(--surface-3); border-radius: 4px; }
  .logsz { position: absolute; left: -3px; top: 0; bottom: 0; width: 6px; z-index: 2; cursor: col-resize; touch-action: none; }
  .logsz:hover, .logsz.drag, .logsz:focus-visible { outline: 0; background: color-mix(in oklab, var(--accent) 45%, transparent); }
  :global(body.resizing), :global(body.resizing *) { cursor: col-resize !important; user-select: none !important; }
  .ll {
    white-space: pre-wrap; overflow-wrap: anywhere; padding: 1px 0;
    border-bottom: 1px solid color-mix(in oklab, var(--border-soft) 50%, transparent);
  }
  .t { color: var(--faint); }
  .n { color: var(--muted); }
  .v { font-weight: 500; }
  .ll.WARNING .v, .ll.WARNING .m { color: var(--warn); }
  .ll.ERROR .v, .ll.ERROR .m, .ll.CRITICAL .v, .ll.CRITICAL .m { color: var(--danger); }
  .ll.DEBUG .m { color: var(--faint); }
  .ll.mark { color: var(--faint); text-align: center; font-style: italic; }
  mark { background: color-mix(in oklab, var(--accent) 35%, transparent); color: inherit; border-radius: 2px; }
  .lognew {
    position: absolute; right: 16px; bottom: 16px; height: 24px; padding: 0 10px; border-radius: 12px;
    border: 1px solid var(--border); background: var(--surface-3); color: var(--fg); cursor: pointer;
    font: 500 11px var(--font-body);
  }
  @media (max-width: 940px) { .logs { width: 300px; max-width: calc(100vw - 424px); } }
</style>
