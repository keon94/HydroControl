// SPDX-License-Identifier: MIT
/**
 * The firmware gate (engine.core.gate). Until the machine is one config/
 * supports, on firmware measured or accepted, the service runs nothing and
 * writes nothing; the page asks the owner, or says the machine isn't
 * supported. Asked when the page opens, and again whenever the readings say
 * the gate shut (the service restarted on unverified firmware) or opened.
 */
import { systemAnswerGate, systemGate, type Gate } from "$client";
import type { Client } from "$client/client";
import { gateFailure } from "./gate";

/** The desktop window's message handler (desktop/window.py), where there is one. */
interface WebKitWindow {
  readonly webkit?: { readonly messageHandlers?: { readonly openchassis?: { postMessage(message: string): void } } };
}

/** What the owner can press: the service's answers, and the dialog's own. */
export type GateChoice = "exit" | "ignore-once" | "ignore" | "close" | "retry";

export class FirmwareGate {
  reply = $state.raw<Gate | null>(null);
  /** Why the last answer didn't go through. */
  error = $state("");
  /** The app was asked to close but this tab couldn't. */
  gone = $state(false);

  readonly #client: Client;
  #held: boolean | null = null;

  constructor(client: Client) {
    this.#client = client;
  }

  /** Whether the gate holds the service, so the dialog shows. */
  get shut(): boolean {
    return this.reply !== null && this.reply.state !== "open";
  }

  async check(): Promise<void> {
    const { data } = await systemGate({ client: this.#client });
    if (!data) return;
    this.reply = data;
    this.#held = data.state !== "open";
  }

  /** Asks again when the readings say the gate shut or opened since it was last asked. */
  heard(held: boolean | null | undefined): void {
    if (held === null || held === undefined || held === this.#held) return;
    this.#held = held;
    void this.check();
  }

  async answer(choice: GateChoice): Promise<void> {
    if (choice === "close") {
      this.#closeApp();
      return;
    }
    if (choice === "retry") {
      await this.check();
      return;
    }
    const { data, error } = await systemAnswerGate({ client: this.#client, body: { choice } });
    if (choice === "exit") {
      this.#closeApp();
      return;
    }
    this.error = data?.ok ? "" : gateFailure(error ?? data);
    // An answer that went through tells the stream the system changed.
    if (data?.ok) await this.check();
  }

  /**
   * The desktop window closes through its message handler; a browser tab
   * the page didn't open can't close itself, so it says so.
   */
  #closeApp(): void {
    const handler = (window as unknown as WebKitWindow).webkit?.messageHandlers?.openchassis;
    if (handler) {
      handler.postMessage("close");
      return;
    }
    window.close();
    this.gone = true;
  }
}
