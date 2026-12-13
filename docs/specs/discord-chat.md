# Discord chat source

Status: **planned** (adapter stub only)

## Goal

Ingest Discord channel messages into TradePit as `chat.event` payloads so OBS /
overlay clients see the same contract as dummy and YouTube sources.

## Triggers

- `TRADEPIT_CHAT_SOURCE=discord`
- Bot token + channel id configured via env

## Inputs / outputs

| Direction | Contract |
|---|---|
| In | Discord Gateway / REST message objects (vendor-only inside adapter) |
| Out | `POST /v1/chat/events` with [`chat_event.schema.json`](../../schemas/chat_event.schema.json) |

Mapping requirements:

- `platform`: `"discord"`
- `author`: display name or username (no token material)
- `text`: message content (plain text; strip secrets if pasted)
- `meta`: optional non-secret ids (channel/message) only

## Layout

- Entry: `integrations/chat/` dispatcher
- Vendor: `integrations/discord/`
- Protocol: `ChatSource` (`name="discord"`, blocking `run()`)
- Async Discord clients are allowed **inside** the adapter only

## Config

Already reserved:

- `TRADEPIT_DISCORD_BOT_TOKEN`
- `TRADEPIT_DISCORD_CHANNEL_ID`

## Non-goals

- Moderation bots, slash-command frameworks, multi-guild fan-out
- Putting discord.py (or similar) imports in `core/` or `api/`

## Test plan

- Unit: vendor fixture → `ChatEvent` mapping
- Contract: posted payload validates as `chat.event`
- Smoke: `TRADEPIT_CHAT_SOURCE=discord` starts without leaking token in logs
