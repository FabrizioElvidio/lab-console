# Author a private service adapter

Select **Custom service**, choose a reviewed JSON file and enter the HTTPS base URL independently. The application stores a copy in the encrypted profile. To update it, use **… → Edit service**. No live reload, public plugin download, Python import or QML evaluation occurs.

Use [the search example](../examples/health.json) with a compatible Meilisearch endpoint. A smaller definition follows.

```json
{
  "version": 1,
  "name": "Worker pool",
  "auth": "Bearer",
  "views": [
    {
      "title": "Workers",
      "path": "/api/workers?limit=50",
      "items": "data.workers",
      "name": "label",
      "status": "health.state",
      "fields": ["site", "queue.length", "checks.0.name"]
    }
  ]
}
```

A response like this produces one worker row.

```json
{"data":{"workers":[{"label":"build-02","health":{"state":"ready"},"site":"home","queue":{"length":2},"checks":[{"name":"disk"}]}]}}
```

| Field | Contract |
|---|---|
| version, name | Integer 1, display name up to 64 characters |
| auth | Empty string, Bearer, token, Basic, X-Api-Key, Private-Token, X-Emby-Token, X-Auth-Token, X-Consul-Token, X-Nomad-Token or X-N8N-API-KEY |
| views | One to 24 uniquely named views with every field present |
| path | Static relative GET path beginning with one slash, appended to the endpoint’s base path. Up to 256 characters from the path allowlist. No template interpolation, credentials, traversal or redirects. |
| items | Dot-separated keys selecting an object or array of objects. Empty string means the response root. |
| name, status | Scalar field paths relative to an item. Empty values use the fallback label or state. |
| fields | Up to 24 scalar field paths. Numeric segments index a list. A literal dot in a JSON key is unsupported. |

A definition is limited to 32 KiB. Field paths have at most eight segments and 100 characters. Only the returned response window is displayed, with up to 5,000 rows and a 12 MiB JSON response cap. The engine does not follow pagination URLs. Use a small explicit window appropriate to the service. Missing or malformed responses should be fixed in the definition or endpoint. A blank column can mean the service did not supply the field.

**Credential handling.** Enter the credential in the profile, never in the manifest. For Basic, enter `username:password`. A read-only API key issued specifically for this service is preferable. The engine rejects several obvious sensitive field names, but arbitrary values may still be sensitive. Treat the definition and endpoint as trusted. A badly designed remote API can change state even through a GET request.

## Add a first-party provider

1. For a standard collection, add a `service(...)` definition in `catalog.py` and document the expected version and authentication. The same validator runs at import. Add its category, display copy and search terms in `directory.py` and update the catalog count test. Confirm its capabilities in the host, Flatpak and private catalogs.
2. For an operation, add an explicit provider implementation, minimal server identity metadata and an action review in `providers.py`. Do not accept a generic command body from JSON. Add a server-side permission check using scoped credentials and re-fetch the target before submission.
3. Add a success fixture, a malformed and missing-field case, a denial test and a stale-object test. Exercise private routing if the provider opens sockets. Keep untrusted string output in plain text. Regenerate the provider catalog with packaging/catalogue.py, then run `make check`.
4. Keep secrets in the profile data model. Avoid service-specific keys, filenames, tokens or headers in UI errors and activity records. Never place the raw response object in a Qt model.
