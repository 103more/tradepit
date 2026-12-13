# Discord integration (commands + license fetch)

Status: **implemented** (REST poll; Gateway optional later)

## Goal

Use Discord for two separate jobs:

1. **License fetch** — read the monthly key from the project community
   channel ② (streamer tier). See [`licensing-and-feature-gates.md`](licensing-and-feature-gates.md).
2. **Trade commands** — on the **streamer's own** Discord command channel,
   accept membership trade posts and turn them into `obs.command` (or future
   trade-share contracts) when the license is valid.

Casual / 雑談 chat is **not** Discord's job in the default product; that stays
on YouTube + わんコメ.

## Triggers

- Process start + periodic license refresh → read channel ②
- Message created in streamer command channel → parse trade command (only if
  `license_ok`)

## Inputs / outputs

| Path | In | Out |
|---|---|---|
| License | Discord channel ② message (`TRADEPIT_LICENSE …`) | In-memory / local license state |
| Commands | Streamer Discord text channel | `obs.command` queue via API (license-gated) |

Do **not** map license messages to `chat.event`.
Do **not** render license tokens to OBS.

Command mapping (when implemented):

- Require configured role(s) on the streamer's guild (general membership course
  or streamer-local equivalent)
- Vendor payloads stay inside `integrations/discord/`
- Domain output uses existing contracts where possible (`obs.command`)

## Layout

- Vendor: `integrations/discord/`
- Entry for workers remains under `integrations/chat/` or a dedicated
  `tradepit` role if command listening is split from `chat`
- Async Discord clients allowed **inside** the adapter only
- License verify logic belongs in `core/` (crypto verify, no Discord SDK)

## Config

- `TRADEPIT_DISCORD_BOT_TOKEN`
- `TRADEPIT_DISCORD_CHANNEL_ID` — streamer command channel
- `TRADEPIT_DISCORD_LICENSE_CHANNEL_ID` — project channel ②
- `TRADEPIT_DISCORD_GUILD_ID` — role checks
- `TRADEPIT_DISCORD_COMMAND_ROLE_ID` — optional allow-list role
- `TRADEPIT_LICENSE_KEY` — env fallback when ② is unread
- `TRADEPIT_LICENSE_PUBLIC_KEY_PATH` / `TRADEPIT_LICENSE_REFRESH_SEC`

Run with `TRADEPIT_CHAT_SOURCE=discord` (`uv run tradepit chat`).

Trade text commands:

- `!trade show <source>`
- `!trade hide <source>`
- `!trade text <source> <body>`

## Feature gate

| License state | Command → OBS / trade share |
|---|---|
| Valid | Process commands |
| Restricted | Ignore / reject commands; no shared trade UI updates |

Own P&amp;L operator actions remain allowed per
[`licensing-and-feature-gates.md`](licensing-and-feature-gates.md).

## Non-goals

- Owner-operated relay that forwards community Discord messages to all
  streamers' machines
- Putting discord.py (or similar) in `core/` or `api/`
- Using Discord as the canonical 雑談 backchannel for on-stream display

## Test plan

- License valid fixture → command produces `obs.command`
- License restricted → command does not enqueue trade-share actions
- Channel ② parser accepts monthly message shape; rejects garbage
- Tokens never appear in logs
