// SPDX-License-Identifier: MIT
/**
 * What a page that edits one thing at a time keeps: the one picked to show
 * (and, where it has coolings, the cooling shown), a draft of it from the
 * first change until Undo or Save, the name Add or Rename is asking for, and
 * what the last action said. The page says what is shown and what a draft
 * is of; this keeps them, and the rules every such page shares:
 *
 * - picking another drops the draft, and says so;
 * - an edit goes to the draft, made from what's shown at the first one;
 * - a draft or a name being typed is unsaved: the page doesn't reload over it.
 *
 * `T` is the page's draft record; `labelOf` names one for "discarded the
 * changes to …".
 */
import type { Naming, Notice } from "../models";

export class EditState<T extends object> {
  /** The one picked to show, by the page's id; null: the page's default. */
  picked = $state<string | null>(null);
  /** The cooling picked to show; null: the one in force. */
  view = $state<string | null>(null);
  /** The changes not saved yet: deeply reactive, so a dragged point redraws only its marks. */
  draft = $state<T | null>(null);
  naming = $state.raw<Naming | null>(null);
  notice = $state.raw<Notice | null>(null);

  readonly #labelOf: (draft: T) => string;

  constructor(labelOf: (draft: T) => string) {
    this.#labelOf = labelOf;
  }

  /** Whether anything here is half-done: a draft, or a name being typed. */
  get unsaved(): boolean {
    return this.draft !== null || this.naming !== null;
  }

  /** Picks `picked` (and the cooling `view`, if given) to show; a draft is dropped, and said. */
  pick(picked: string | null, view?: string | null): void {
    const dropped = this.draft ? this.#labelOf(this.draft) : null;
    this.draft = null;
    this.naming = null;
    this.picked = picked;
    if (view !== undefined) this.view = view;
    this.notice = dropped ? { text: `discarded the changes to ${dropped}` } : null;
  }

  /**
   * The draft an edit goes to: the one there, if it's of what's shown
   * (`current`), else a new one from `make()`.
   */
  edit(args: { current: boolean; make: () => T }): T {
    if (!this.draft || !args.current) {
      this.draft = args.make();
      this.notice = null;
    }
    return this.draft;
  }

  /** Drops the draft: what's shown is what's saved again. */
  undo(): void {
    this.draft = null;
    this.notice = null;
  }

  /** Asks for a name, under the profiles. */
  ask(naming: Naming): void {
    this.naming = naming;
  }

  /** Says how an action went, until the next. */
  say(text: string, bad = false): void {
    this.notice = bad ? { text, bad } : { text };
  }
}
