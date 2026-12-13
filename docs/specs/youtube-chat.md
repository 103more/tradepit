# YouTube live chat

Status: **deferred / non-default**

## Product decision

Casual chat (雑談) for TradePit-powered streams uses:

- **YouTube live chat** as the system of record (channel subscriber access is
  enforced by YouTube)
- **わんコメ** (or equivalent) for on-screen display

TradePit **does not** need to ingest YouTube chat for the default product path.

See [`licensing-and-feature-gates.md`](licensing-and-feature-gates.md).

## Goal (only if revisited later)

Optional adapter to normalize YouTube live chat into `chat.event` for custom
overlays that are not わんコメ.

## Current triggers

None for the default deployment. `TRADEPIT_CHAT_SOURCE=youtube` remains a
stub and must not be required to stream.

## Non-goals (default product)

- Replacing わんコメ
- Using YouTube chat as the trade-command bus (that is Discord, license-gated)
- Blocking 雑談 when the TradePit license is missing

## Config

- `TRADEPIT_YOUTUBE_API_KEY` — reserved for a future optional adapter only

## Test plan

N/A until an optional adapter is explicitly scheduled.
