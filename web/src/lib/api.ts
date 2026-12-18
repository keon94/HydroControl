// SPDX-License-Identifier: MIT
/**
 * The page's connection to the daemon: the generated client (`$client`),
 * set up for this page. Every call in the page goes through the client this
 * returns, passed as `{ client }`, so nothing relies on the generated module's
 * shared instance.
 */
import { createClient, createConfig, type Client } from "$client/client";
import { TOKEN_HEADER } from "./consts";
import type { Notice, Session } from "./models";

/** What the page needs told about the daemon's replies. */
export interface ApiEvents {
  /** The daemon refused a change for want of the token: this page is read-only. */
  readonly onReadOnly: () => void;
}

/**
 * Makes a client for `session`: a change (anything but a GET) carries the
 * token, as does a GET the API marks as guarded (the log's stream), and a
 * refusal for want of it is reported once through `events`.
 */
export function connectApi(session: Session, events: ApiEvents): Client {
  const client = createClient(createConfig({ baseUrl: "", auth: session.token || undefined }));
  client.interceptors.request.use((request) => {
    if (request.method !== "GET") request.headers.set(TOKEN_HEADER, session.token);
    return request;
  });
  client.interceptors.response.use(async (response) => {
    if (response.status === 403 && (await refusedForToken(response))) events.onReadOnly();
    return response;
  });
  return client;
}

/** Whether a 403 is the token guard's (`{"token": false}`), not another refusal. */
async function refusedForToken(response: Response): Promise<boolean> {
  try {
    const body: unknown = await response.clone().json();
    return typeof body === "object" && body !== null && "token" in body && body.token === false;
  } catch {
    return false;
  }
}

/** What a failed call says: the daemon's error, else that nothing answered. */
export function failureText(error: unknown): string {
  if (typeof error === "object" && error !== null && "error" in error && typeof error.error === "string") {
    return error.error;
  }
  return "no response";
}

/** A notice for a call's outcome: `done` when it went through, else its failure. */
export function noticeOf(args: { ok: boolean; done: string; error: unknown }): Notice {
  return args.ok ? { text: args.done } : { text: `failed: ${failureText(args.error)}`, bad: true };
}
