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
| `tradepit-api` | Public HTTP/WebSocket gateway and health endpoint |
| `tradepit-chat` | Chat platform adapters (e.g. YouTube) |
| `tradepit-obs` | OBS WebSocket command bridge |

Shared Python code lives in `src/tradepit/`. Process boundaries are Docker
services named `tradepit-*`.

## Contracts

- Chat events: [`schemas/chat_event.schema.json`](../../schemas/chat_event.schema.json)
- OBS commands: [`schemas/obs_command.schema.json`](../../schemas/obs_command.schema.json)

Configuration is environment-only (`TRADEPIT_*`).

## Non-goals (for this public repository)

- Proprietary strategy or brokerage execution logic
- Hard-coded private hosts, account IDs, or credentials
