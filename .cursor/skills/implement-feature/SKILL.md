---
name: implement-feature
description: Implements one TradePit feature slice from spec through tests. Use when starting or continuing a GitHub Issue, adding a schema or API, or when the user asks to implement a documented feature.
---

# Implement a TradePit feature

Use this skill for one Issue-sized feature slice. Do not skip ahead of the
contract.

## Checklist

- [ ] GitHub Issue exists and names the spec
- [ ] Spec is in `docs/specs/` with acceptance criteria
- [ ] Schema and core landed before API or adapters
- [ ] Role agents did only their directories
- [ ] `verifier` ran independently
- [ ] `security-auditor` ran if license, Discord, OBS, env, or HTTP input changed

## Steps

1. Read `AGENTS.md`, the Issue, and the feature spec.
2. If the spec is missing or still draft, delegate to `spec-author` and stop.
3. Delegate `schema-core` for `schemas/` and `src/tradepit/core/`.
4. After the contract is stable, delegate `api-implementer` and, if needed,
   `adapter-implementer`.
5. Keep vendor SDKs out of `core/` and `api/`.
6. Add or update tests with fixtures that contain no secrets.
7. Run:

```bash
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

8. Delegate `verifier`. If license, Discord, OBS, logging, or env vars changed,
   also delegate `security-auditor`.
9. Hand off with the `open-pr` skill. Do not merge.

## Stop conditions

- Spec and Issue disagree
- Schema is still changing
- A check needs OBS Studio, a live Discord guild, or a human visual review
