// SPDX-License-Identifier: MIT
/**
 * The lint rules: AGENTS.md's coding practices, as far as a linter can hold
 * them. What it can't (verb names, a module per concept, documentation) stays
 * with review.
 *
 *   functions never over 100 lines     max-lines-per-function (aim for 50)
 *   files preferably under 500 lines   max-lines (a disable comment says why)
 *   low cognitive complexity           complexity
 *   more than two parameters: named    max-params 2 -> pass one options object
 *   type hints on every function       explicit-function-return-type, no any
 *   @override                          tsconfig's noImplicitOverride
 *   no global variables                no-restricted-globals for implicit ones
 */
import js from "@eslint/js";
import { defineConfig } from "eslint/config";
import svelte from "eslint-plugin-svelte";
import ts from "typescript-eslint";

export default defineConfig(
  { ignores: ["dist/", "client/", "node_modules/"] },
  js.configs.recommended,
  ...ts.configs.strictTypeChecked,
  ...svelte.configs.recommended,
  {
    languageOptions: {
      parserOptions: {
        project: ["./tsconfig.json", "./tsconfig.node.json"],
        extraFileExtensions: [".svelte"],
        tsconfigRootDir: import.meta.dirname,
      },
    },
  },
  {
    files: ["**/*.svelte", "**/*.svelte.ts"],
    languageOptions: { parserOptions: { parser: ts.parser } },
  },
  {
    rules: {
      "max-lines-per-function": ["error", { max: 100, skipBlankLines: true, skipComments: true }],
      "max-lines": ["error", { max: 500, skipBlankLines: true, skipComments: true }],
      complexity: ["error", 12],
      "max-params": ["error", 2],
      "@typescript-eslint/explicit-function-return-type": ["error", { allowExpressions: true }],
      "@typescript-eslint/no-explicit-any": "error",
      "@typescript-eslint/naming-convention": [
        "error",
        { selector: "typeLike", format: ["PascalCase"] },
        { selector: "function", format: ["camelCase", "PascalCase"] },
      ],
      "no-restricted-globals": ["error", "name", "status", "event"],
      eqeqeq: "error",
      // TypeScript resolves every name already, and knows the browser's
      // globals from tsconfig's lib; this rule doesn't (typescript-eslint's advice).
      "no-undef": "off",
    },
  },
);
