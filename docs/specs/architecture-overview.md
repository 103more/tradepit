# Architecture overview (draft)

## Goals

TradePit is a chat streaming companion for stock traders. Public code stays
loosely coupled so market-data feeds, OBS, and chat platforms can be swapped
without embedding proprietary logic.

## Architecture style

TradePit uses **contract-first Ports & Adapters**:

- `schemas/` holds cross-service contracts
- `core/` holds pure domain models
- `api/` is the inbound port
- `integrations/` holds outbound vendor adapters
- `tradepit-*` Docker services are process boundaries

New features must follow [`feature-template.md`](feature-template.md).

## Services

```text
Browser / clients
       |
       v
  tradepit-api   <--- JSON chat events ---  tradepit-chat
       |
       +--------- JSON OBS commands ---->  tradepit-obs
```

| Service | Responsibility |
|---|---|
| `tradepit-api` | Public HTTP gateway (`/health`, chat events, disclaimer, OBS command queue) |
| `tradepit-chat` | Chat source adapters (`dummy` now; Discord/YouTube later) |
| `tradepit-obs` | OBS command consumer (poll API, apply via OBS WebSocket) |

Shared Python code lives in `src/tradepit/`. Process boundaries are Docker
services named `tradepit-*`.

## Chat sources

`TRADEPIT_CHAT_SOURCE` selects the chat adapter:

| Value | Status |
|---|---|
| `dummy` | Implemented — periodic synthetic `chat_event` POSTs |
| `discord` | Reserved (env placeholders only) |
| `youtube` | Reserved (env placeholders only) |

Dummy path (current default):

```text
tradepit-chat (dummy) --POST /v1/chat/events--> tradepit-api --GET /v1/chat/events--> clients
```

Discord will later emit the same `chat_event` contract without changing the API
surface.

## Disclaimer overlays

Canonical text lives in [`content/disclaimer.md`](../../content/disclaimer.md).

Occasions: `stream_start`, `stream_end`, `lunch_break`.

```text
operator --POST /v1/disclaimer/show--> tradepit-api
                                      |
                                      +-- enqueue obs.command text.set + source.show
                                      v
                              GET /v1/obs/commands
                                      |
                                      v
                                 tradepit-obs (poll/log)
```

`POST /v1/disclaimer/hide` enqueues `source.hide` for `TRADEPIT_OBS_DISCLAIMER_SOURCE`.
`GET /v1/disclaimer` returns the title/body for browser sources or operators.

`tradepit-obs` maps queued commands to OBS WebSocket requests:

- `text.set` → `SetInputSettings`
- `source.show` / `source.hide` → `SetSceneItemEnabled`
- `scene.switch` → `SetCurrentProgramScene`

## Contracts

- Chat events: [`schemas/chat_event.schema.json`](../../schemas/chat_event.schema.json)
- Disclaimer show request: [`schemas/disclaimer_request.schema.json`](../../schemas/disclaimer_request.schema.json)
- OBS commands: [`schemas/obs_command.schema.json`](../../schemas/obs_command.schema.json)

Configuration is environment-only (`TRADEPIT_*`).

## Non-goals (for this public repository)

- Proprietary strategy or brokerage execution logic
- Hard-coded private hosts, account IDs, or credentials
