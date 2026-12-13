# Logging

## Goal

Operational logs use the stdlib `logging` module driven by `TRADEPIT_LOG_LEVEL`.

## Rules

- Each process calls `configure_logging(settings.log_level)` at startup
- Logger names: `tradepit.<area>` (examples: `tradepit.api`, `tradepit.obs`)
- No `print` for service lifecycle or errors
- Never log tokens, passwords, or API keys (booleans like `token set=True` are OK)

## Levels

| Level | Use |
|---|---|
| DEBUG | request lines, verbose adapter detail |
| INFO | listen/connect/applied command summaries |
| WARNING | retryable failures (poll/connect) |
| ERROR | apply failures that drop work mid-batch |
