# The daemon's API

Generated from the daemon's routes; don't edit what's generated. Each
client lives beside the code that uses it, so no tree mixes Python and
TypeScript.

| Path | What |
|---|---|
| `api/openapi.json` | the API, built from the routers (`engine/server/schema.py`) |
| `web/client/` | TypeScript fetch client, for the page (`@hey-api/openapi-ts`, pinned in `web/package-lock.json`) |
| `desktop/client/openchassis_client/` | Python client, for the window and the tray (`openapi-python-client`, pinned in uv's `clients` group) |
| `api/generate.py` | makes all three: `make clients` |

After changing a route, run `make clients` and commit what it changes; the
suite fails while `openapi.json` doesn't match the routes
(`tests/ui/test_clients.py`). It needs `uv` and `npm`, and it runs as you,
never as root: `make install` runs it first and, under `sudo`, hands back to
your user.

Requests that write, and the guarded reads, need the daemon's token, from
`/run/openchassis/token`, in the `X-OpenChassis-Token` header. The schema
states it as the `token` security scheme, so both clients take it as an
API key:

```ts
import { client } from '$client/client.gen';           // in web/src
client.setConfig({ baseUrl: 'http://127.0.0.1:8781', auth: () => token });
```

```python
from desktop.client.openchassis_client import AuthenticatedClient
c = AuthenticatedClient(base_url="http://127.0.0.1:8781", token=token,
                        prefix="", auth_header_name="X-OpenChassis-Token")
```
