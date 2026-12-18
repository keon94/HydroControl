// SPDX-License-Identifier: MIT
/**
 * The page's connection to the daemon: the generated client (`$client`),
 * set up for this page. Every call in the page goes through the client this
 * returns, passed as `{ client }`, so nothing relies on the generated module's
 * shared instance.
 */
import { createClient, createConfig, type Client } from "$client/client";
import { TOKEN_HEADER } from "./consts";
import type { Session } from "./models";

/** What the page needs told about the daemon's replies. */
export interface ApiEvents {
  /** The daemon refused a change for want of the token: this page is read-only. */
  readonly onReadOnly: () => void;
}

/**
 * Makes a client for `session`: a change (anything but a GET) carries the
 * token, and a refusal for want of it is reported once through `events`.
 */
export function connectApi(session: Session, events: ApiEvents): Client {
  const client = createClient(createConfig({ baseUrl: "" }));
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
