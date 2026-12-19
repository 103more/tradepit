# Licensing and feature gates

Status: **accepted** (core + Discord fetch/commands implemented)

## Goal

Keep TradePit a **self-hosted** kit for streamers while limiting
**trade-sharing** features to operators who can read the monthly license key
from the project Discord membership channel (streamer tier).

Casual chat on the stream remains available without a TradePit license
(via YouTube + わんコメ). Without a valid key, the streamer can still report
**their own** P&amp;L locally, but cannot run **shared / interactive trade**
features driven by membership commands.

## Deployment model (decided)

- Each streamer runs TradePit on **their own** machine/channel.
- The project owner provides **software + membership key distribution only**.
- **No** shared hosting, relay API, or always-on owner compute for stream paths.
- Public repository (GPL): code is visible; access control is via **secrets +
  signed monthly keys + Discord channel visibility**, not DRM theater.

## External chat vs TradePit

| Concern | System of record | TradePit role |
|---|---|---|
| Casual chat (雑談) | YouTube live chat; on-screen via **わんコメ** | **Out of scope** (do not ingest for display) |
| Trade commands / shared trade UI | Streamer's Discord command channel | In scope when license **valid** |
| Monthly license key | Project Discord channel ② (streamer tier) | Fetch + verify; never show on stream |

## Discord channels (project community)

| Channel | Membership | Purpose |
|---|---|---|
| ② license channel | Streamer-tier membership only | Post monthly key (typically on the 1st) |
| (optional) community channels | General / streamer tiers | Community only; **not** the per-stream command bus |

Command execution for a given broadcast uses the **streamer's own Discord**
(bot token + command channel configured in that streamer's `.env`), not the
owner's servers as a message relay.

## Monthly key lifecycle

1. On (or around) the **1st of each month**, the owner posts a signed license
   payload to Discord channel ②.
2. Suggested message shape (exact schema to be added under `schemas/` at
   implementation time):

   ```text
   TRADEPIT_LICENSE YYYY-MM
   <signed-token>
   ```

3. Each TradePit instance **fetches** the latest matching message from channel ②
   at **process start** and on a **periodic refresh** (recommended: every
   6–24 hours, and/or at day boundary).
4. Verification is **offline** with a **public key shipped in the repo**.
   The signing private key never enters the repository or streamer hosts.
5. On success, enable trade-sharing feature pack.
6. On failure (cannot read ②, bad signature, expired period, missing bot
   permission), enter **restricted mode** (fail-closed for trade sharing only).

### Token contents (logical)

- `tier`: `streamer`
- `period` or `exp`: calendar month / expiry instant
- Signature over the payload (e.g. Ed25519)

A single shared monthly token for all streamer-tier members is acceptable for
v1. Per-user tokens may be added later for individual revocation.

## Feature matrix

| Capability | License valid | Restricted mode |
|---|---|---|
| YouTube casual chat + わんコメ overlay | Yes (external) | Yes (external) |
| Local / operator-only own P&amp;L display | Allowed | Allowed |
| Membership trade commands → screen changes | **Allowed** | **Blocked** |
| Shared trade-result overlays from others | **Allowed** | **Blocked** |
| Disclaimer / basic OBS utilities | Allowed | Allowed (unless separately gated later) |
| Process start | Continues | Continues (degraded) |

Restricted mode means the stream defaults to **self-reported P&amp;L only**,
without interactive trade sharing.

## Security rules

- Never put the license token on stream, in public chat, logs at INFO, or git.
- Log only booleans / error codes (e.g. `license_ok=false`, `reason=expired`).
- Channel ② read credentials stay in streamer `.env` (`TRADEPIT_*`); empty
  placeholders in `.env.example` only.
- Treat license checks as an **honor + friction** gate on a public codebase;
  membership terms should forbid key redistribution.

## Config (to add at implementation)

Document each new variable in `.env.example` and `README.md` when coded. Expected:

- Bot (or read) token able to see channel ②
- Channel ② snowflake id
- Optional path override for cached license file
- Refresh interval

Existing `TRADEPIT_DISCORD_BOT_TOKEN` / channel id may be split into
**license-read** vs **command-listen** settings if one bot cannot cover both
guilds cleanly.

## Non-goals

- Owner-hosted license activation HTTP API
- Phone-home telemetry
- Hard DRM that survives determined patching of public source
- Using channel ② messages as on-stream chat.event content
- Fetching YouTube chat inside TradePit for the default product path

## Settlement API (H6)

`POST /v1/settlement/commands` and `POST /v1/settlement/commands/parse` follow
the same trade-share gate as `POST /v1/obs/commands`:

- `trade_share_allowed` **true** → any valid `author` may persist.
- **Restricted** → only commands whose `author` exactly matches
  `TRADEPIT_OPERATOR_DISPLAY_NAME` (after strip) are stored; others return
  `403` with `trade_share_restricted`.
- If `TRADEPIT_OPERATOR_DISPLAY_NAME` is empty in restricted mode, **all**
  settlement writes are rejected (fail-closed until the streamer sets their
  display name).

`GET /v1/settlement/snapshot` stays readable. Restricted mode (H15) returns
operator-only aggregation: commands whose `author` matches
`TRADEPIT_OPERATOR_DISPLAY_NAME`. Shared rows already stored while the license
was valid stay in the log but do not appear on the restricted snapshot or
overlay. An empty operator display name yields an empty snapshot. Details:
[`own-pnl-only-mode.md`](own-pnl-only-mode.md).

## Test plan

- Valid signed current-month token → trade-share routes/adapters enabled
- Expired / tampered / missing token → trade-share disabled; process stays up
- Cannot read Discord ② → restricted mode
- Logs never contain raw token
- Refresh after month rollover drops to restricted without restart (if interval elapsed)

## Related specs

- [`architecture-overview.md`](architecture-overview.md)
- [`discord-chat.md`](discord-chat.md) — command path (license-gated)
- [`youtube-chat.md`](youtube-chat.md) — deferred / non-default
