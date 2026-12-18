// SPDX-License-Identifier: MIT
/**
 * How the page is built and served while it is being worked on.
 *
 *   npm run build   src/ -> dist/: plain HTML, JS and CSS, which hydroc-server
 *                   serves. Nothing here runs when the page is in use.
 *   npm run dev     a development server with hot reload on :5173; /api goes
 *                   on to the daemon, so the page talks to the real thing.
 */
import { svelte } from "@sveltejs/vite-plugin-svelte";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";

import { sourceStamp } from "./build/source-stamp.ts";

const DAEMON = "http://127.0.0.1:8781";

export default defineConfig({
  // Relative asset paths: the same build works wherever it is mounted
  // (/next/ while the old page is still at /).
  base: "./",
  plugins: [svelte(), sourceStamp()],
  resolve: {
    alias: { $client: fileURLToPath(new URL("./client", import.meta.url)) },
  },
  build: { outDir: "dist", emptyOutDir: true, target: "es2022" },
  server: {
    host: "127.0.0.1",
    proxy: { "/api": DAEMON },
  },
});
