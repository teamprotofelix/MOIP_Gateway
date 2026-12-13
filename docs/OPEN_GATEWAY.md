# Open Gateway Interface

Gateway 0.9.0; static API contract 1.0.0. GET only. Discovery: /api/v1/index.json. Client-side filtering, no server-side query processing, no remote execution, authentication, MCP or AI invocation. Missing paths return the hosting platform's 404.

The discovery resource enumerates actual paths and schemas. Services and intents are projected from validated registries, capability IDs derive from registered intent IDs and primary services, not executable I/O contracts. Ecosystem mappings retain unresolved status. Knowledge is derived from the approved publication and search segments, not raw Markdown. External references never include bodies. Observation statistics cover retained raw samples, not a guarantee of availability; compute freshness at query time (<=2h fresh, <=6h delayed, otherwise stale). HTTP/TLS does not establish functional health.

Static and observation manifests independently enumerate resource digests and byte lengths; they exclude themselves, and the static manifest excludes dynamic observations. Digests establish byte equality, not author identity or truth. Read discovery and the relevant manifest from the same environment, verify content bytes before use, and reject version or hash mismatches. The existing legacy API remains unchanged.

Developer Center: /developers.html (ko), /en/developers.html, /ja/developers.html. Browser Explorer checks actual response, bounded JSON, manifest digest and supported schema constraints; semantic/reference verification is build-side only and is not reported as a browser check. Core discovery, service list and static manifest are precached; per-document resources and observations are not. Browser CORS depends on the hosting response.

Examples:

```sh
curl -fsS https://moip.ai.kr/api/v1/services.json
```

```python
import json
from urllib.request import urlopen
with urlopen('https://moip.ai.kr/api/v1/services.json', timeout=10) as response:
    print(json.load(response)['data'])
```

AI agents: discover services and capabilities; inspect related published knowledge; distinguish registered relationships from operational integration; compute observation age; cite source versions; obtain human review. Public data does not grant authority to submit data or invoke services.
