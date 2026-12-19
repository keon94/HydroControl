// SPDX-License-Identifier: MIT
/**
 * A Vite plugin that stamps dist/ with what it was built from.
 *
 * dist/ is committed, so a bundle or a checkout without node still has the
 * page. The stamp lets the Python suite tell when it has gone stale
 * (tests/ui/test_web_build.py recomputes the same hash): a source changed
 * and nobody ran `make web`.
 *
 * The hash covers every input that shapes the output, as sorted relative
 * paths, each followed by the sha256 of its bytes.
 */
import { createHash } from "node:crypto";
import { readdirSync, readFileSync, type Stats, statSync } from "node:fs";
import { dirname, join, relative, sep } from "node:path";
import type { Plugin } from "vite";

/** The files and folders dist/ is made from, relative to web/. */
export const INPUTS = [
  "index.html", "package-lock.json", "tsconfig.json", "vite.config.ts",
  "build", "client", "public", "src",
];

const STAMP = "source.json";

/** Every file under `path` (or `path` itself), as paths relative to `root`. */
function listFiles(root: string, path: string): string[] {
  const full = join(root, path);
  let entry: Stats;
  try {
    entry = statSync(full);
  } catch {
    return [];                          // an input that doesn't exist yet (public/)
  }
  if (!entry.isDirectory()) {
    return [relative(root, full).split(sep).join("/")];
  }
  return readdirSync(full).flatMap((name: string) => listFiles(root, join(path, name)));
}

/** The hash of the inputs under `root`, as tests/ui/test_web_build.py makes it. */
export function hashSources(root: string): string {
  const files = INPUTS.flatMap((p) => listFiles(root, p)).sort();
  const all = createHash("sha256");
  for (const file of files) {
    const one = createHash("sha256").update(readFileSync(join(root, file))).digest("hex");
    all.update(`${file}\n${one}\n`);
  }
  return all.digest("hex");
}

/** The plugin: writes dist/source.json beside the build. */
export function sourceStamp(): Plugin {
  return {
    name: "openchassis-source-stamp",
    apply: "build",
    generateBundle(): void {
      const root = dirname(import.meta.dirname);
      this.emitFile({
        type: "asset",
        fileName: STAMP,
        source: JSON.stringify({ sha256: hashSources(root) }, null, 2) + "\n",
      });
    },
  };
}
