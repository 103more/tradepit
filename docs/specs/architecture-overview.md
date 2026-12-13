# Architecture overview (draft)

## Goals

TradePit is a chat streaming companion for stock traders. Public code stays
loosely coupled so market-data feeds, OBS, and chat platforms can be swapped
without embedding proprietary logic.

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
| `tradepit-api` | Public HTTP gateway (`/health`, `/v1/chat/events`) |
| `tradepit-chat` | Chat source adapters (`dummy` now; Discord/YouTube later) |
| `tradepit-obs` | OBS WebSocket command bridge |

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

## Contracts

- Chat events: [`schemas/chat_event.schema.json`](../../schemas/chat_event.schema.json)
- OBS commands: [`schemas/obs_command.schema.json`](../../schemas/obs_command.schema.json)

Configuration is environment-only (`TRADEPIT_*`).

## Non-goals (for this public repository)

- Proprietary strategy or brokerage execution logic
- Hard-coded private hosts, account IDs, or credentials
