# YouTube live chat source

Status: **planned** (adapter stub only)

## Goal

Poll YouTube live chat and normalize messages to `chat.event` for the same
downstream consumers as dummy/Discord.

## Triggers

- `TRADEPIT_CHAT_SOURCE=youtube`
- API key (and later live chat id / video id) via env

## Inputs / outputs

| Direction | Contract |
|---|---|
| In | YouTube Data API liveChatMessages (vendor-only inside adapter) |
| Out | `POST /v1/chat/events` with [`chat_event.schema.json`](../../schemas/chat_event.schema.json) |

Mapping requirements:

- `platform`: `"youtube"`
- `author`: channel display name
- `text`: message text
- `meta`: optional non-secret video/liveChat ids

## Layout

- Entry: `integrations/chat/` dispatcher
- Vendor: `integrations/youtube/`
- Protocol: `ChatSource` (`name="youtube"`, blocking `run()`)
- HTTP polling may stay sync; if async HTTP is added later, keep it inside the adapter

## Config

Already reserved:

- `TRADEPIT_YOUTUBE_API_KEY`

Future (add only when implementing): live video / chat id env vars with
`.env.example` + README rows.

## Non-goals

- Super Chat monetization UI
- Full YouTube Studio replacement
- Vendor SDK usage outside `integrations/youtube/`

## Test plan

- Unit: API fixture → `ChatEvent` mapping
- Contract: posted payload validates as `chat.event`
- Smoke: missing API key logs a clear warning and does not crash-loop spam secrets
