# The daemon's API clients

Generated from the daemon's routes; don't edit what's generated.

| Path | What |
|---|---|
| `openapi.json` | the API, built from the routers (`hydroc/server/schema.py`) |
| `ts/src/` | TypeScript fetch client (`@hey-api/openapi-ts`, pinned in `ts/package-lock.json`) |
| `py/hydroc_client/` | Python client (`openapi-python-client`, pinned in uv's `clients` group) |
| `generate.py` | makes all three: `make clients` |

After changing a route, run `make clients` and commit what it changes; the
suite fails while `openapi.json` doesn't match the routes
(`tests/ui/test_clients.py`). It needs `uv` and `npm`, and it runs as you,
never as root: `make install` runs it first and, under `sudo`, hands back to
your user.

Requests that write, and the guarded reads, need the daemon's token, from
`/run/hydroc/token`, in the `X-HydroControl-Token` header. The schema
states it as the `token` security scheme, so both clients take it as an
API key:

```ts
import { client } from './ts/src/client.gen';
client.setConfig({ baseUrl: 'http://127.0.0.1:8781', auth: () => token });
```

```python
from ui.clients.py.hydroc_client import AuthenticatedClient
c = AuthenticatedClient(base_url="http://127.0.0.1:8781", token=token,
                        prefix="", auth_header_name="X-HydroControl-Token")
```
