# Architecture overview (draft)

## Goals

TradePit is a **self-hosted** streaming companion kit for stock-trader
broadcasters. Each streamer runs their own processes. The public repository
ships contracts and adapters; the project owner does **not** host stream-path
compute for operators.

Casual chat stays on **YouTube + わんコメ**. Trade sharing and interactive
screen updates are **license-gated** via a monthly key on Discord channel ②.
Details: [`licensing-and-feature-gates.md`](licensing-and-feature-gates.md).

## Architecture style

TradePit uses **contract-first Ports & Adapters**:

- `schemas/` holds cross-service contracts
- `core/` holds pure domain models (sync-only; includes future license verify)
- `api/` is the inbound port (sync stdlib HTTP)
- `integrations/` holds outbound vendor adapters (async allowed inside only)
- `tradepit-*` Docker services are process boundaries

New features must follow [`feature-template.md`](feature-template.md).
Runtime rules: logging, HTTP errors, OBS ack, deps — see `.cursor/rules/tradepit-*.mdc`.

## Product data paths

```text
YouTube live chat ──► わんコメ ──► on-stream 雑談 (outside TradePit)

Project Discord ② (streamer tier)
       │  monthly TRADEPIT_LICENSE post
       ▼
streamer TradePit ── fetch/verify at start + refresh
       │
       ├─ license OK  → trade-share / Discord commands enabled
       └─ license fail → restricted: own P&L only, no shared trade UI

Streamer Discord (command channel)
       │  membership trade commands (only if license OK)
       ▼
  tradepit-api ── obs.command queue ──► tradepit-obs ──► OBS
```

## Services

```text
Browser / clients
       |
       v
  tradepit-api   <--- events / commands ---  workers (chat/discord)
       |
       +-- GET  /v1/obs/commands -----------> tradepit-obs
       +-- POST /v1/obs/commands/ack <------- (after successful apply)
```

| Service | Responsibility |
|---|---|
| `tradepit-api` | HTTP gateway (`/health`, chat buffer, disclaimer, OBS queue + ack) |
| `tradepit-chat` | Worker entry (`integrations/chat`); dummy today; Discord later |
| `tradepit-obs` | Poll → apply via OBS WebSocket → ack |

Shared Python code lives in `src/tradepit/`. Process boundaries are Docker
services named `tradepit-*`.

## Chat / command sources

| Source | Status | Role |
|---|---|---|
| `dummy` | Implemented | Local smoke posts to `chat.event` |
| Discord commands | Planned | Trade-share commands; **license-gated** |
| Discord channel ② | Planned | Monthly license fetch only |
| YouTube inside TradePit | Deferred | Default product uses わんコメ instead |

`TRADEPIT_CHAT_SOURCE` currently selects a single worker adapter. The accepted
product model needs Discord license fetch + command listen without replacing
わんコメ; implementation may split env/roles later without breaking
`chat.event` / `obs.command` contracts.

Dummy path (current default):

```text
tradepit-chat (dummy) --POST /v1/chat/events--> tradepit-api --GET /v1/chat/events--> clients
```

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
                                 tradepit-obs (apply + ack)
```

`POST /v1/disclaimer/hide` enqueues `source.hide` for `TRADEPIT_OBS_DISCLAIMER_SOURCE`.
`GET /v1/disclaimer` returns the title/body for browser sources or operators.

`tradepit-obs` mapping:

- `text.set` → `SetInputSettings`
- `source.show` / `source.hide` → `SetSceneItemEnabled`
- `scene.switch` → `SetCurrentProgramScene`

## Contracts

- Chat events: [`schemas/chat_event.schema.json`](../../schemas/chat_event.schema.json)
- Disclaimer show request: [`schemas/disclaimer_request.schema.json`](../../schemas/disclaimer_request.schema.json)
- OBS commands: [`schemas/obs_command.schema.json`](../../schemas/obs_command.schema.json)
- OBS ack: [`schemas/obs_command_ack.schema.json`](../../schemas/obs_command_ack.schema.json)
- HTTP errors: [`schemas/http_error.schema.json`](../../schemas/http_error.schema.json)

Queue semantics: [`obs-command-queue.md`](obs-command-queue.md).
License / gates: [`licensing-and-feature-gates.md`](licensing-and-feature-gates.md).

Configuration is environment-only (`TRADEPIT_*`).

## Non-goals (for this public repository)

- Proprietary strategy or brokerage execution logic
- Hard-coded private hosts, account IDs, or credentials
- Owner-hosted stream relay or license activation API
- Replacing わんコメ for default 雑談 display
