# HTTP error responses

## Goal

Keep `tradepit-api` error JSON stable for clients and workers.

## Contract

[`schemas/http_error.schema.json`](../../schemas/http_error.schema.json)

```json
{"error": "not_found", "detail": "optional explanation"}
```

- `error`: required snake_case machine code
- `detail`: optional, never include secrets

Build with `tradepit.core.http_error.http_error(...)`.

## Non-goals

- Problem+JSON / RFC 7807 migration (revisit only with a version bump note)
- Wrapping successful responses in an envelope
