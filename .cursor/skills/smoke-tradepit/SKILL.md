---
name: smoke-tradepit
description: Runs TradePit lint, tests, and local API smoke checks. Use when verifying a change, checking a Cloud Agent environment, or when the user asks for a smoke test.
---

# Smoke TradePit

Prefer commands over reading code. Default smoke uses dummy chat and does not
need Discord or OBS secrets.

## Always run

```bash
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

## API smoke

Start the API, then check health. Stop the process when finished.

```bash
uv run tradepit api
```

In another shell:

```bash
curl http://127.0.0.1:8080/health
curl http://127.0.0.1:8080/v1/license
curl http://127.0.0.1:8080/v1/chat/events
curl http://127.0.0.1:8080/v1/disclaimer
```

Use the curl examples in `README.md` for disclaimer and OBS queue checks.

## Do not fake these as passed

Mark **needs local/human check** when the work requires:

- OBS Studio WebSocket
- A real Discord guild or channel ②
- Overlay visuals in a browser source
- The license signing private key

Cloud Agents may run the Always run and API smoke sections. They must not load
the license private key.

## Report

- Commands run and exit status
- Failed checks with the relevant output
- Blocked checks that need local hardware or a human
