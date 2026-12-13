# Feature template

Use this checklist for every new TradePit feature.

## 1. Spec

Create `docs/specs/<feature>.md` with:

- Goal
- Triggers / occasions
- Inputs and outputs
- Non-goals
- Test plan

## 2. Contract

If the feature crosses a service or client boundary:

- Add or update `schemas/<name>.schema.json`
- Prefer extending existing contracts (`obs.command`; `chat.event` only for intentional chat producers) when possible

## 3. Core

Add `src/tradepit/core/<name>.py`:

- Typed model
- `from_dict` / `to_dict` (or equivalent)
- Validation errors as domain exceptions
- No vendor SDK imports

## 4. Inbound port (`api`)

- Add HTTP routes or enqueue paths
- Keep handlers thin: parse → core → store/dispatch

## 5. Outbound adapter (`integrations`)

Only when talking to OBS, Discord, YouTube, etc.:

- Put vendor code under `src/tradepit/integrations/<vendor>/`
- Follow `.cursor/rules/tradepit-adapters.mdc`: 雑談 stays on わんコメ; Discord license and trade commands are not `chat.event`; `ChatSource` is for intentional `chat.event` producers (dummy smoke)
- Map core contracts to vendor APIs here
- Follow `tradepit-deps.mdc`

## 6. Config

- Add fields to `src/tradepit/config.py`
- Add placeholders to `.env.example`
- Document each new `TRADEPIT_*` variable in `README.md`

## 7. Tests

- Core unit tests
- API or adapter contract tests
- Keep fixtures free of secrets

## 8. Smoke check

Document local verification, for example:

```bash
uv run tradepit api
uv run tradepit <service>
curl http://127.0.0.1:8080/...
```

## Architecture reminder

```text
schemas/  ->  core/  ->  api/ (in)  +  integrations/ (out)  ->  tradepit-* processes
```

This is the TradePit equivalent of SOBA-style simple composition:
compose features through explicit contracts, not through hidden coupling.
