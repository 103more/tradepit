# Contributing to tradepit

Thanks for contributing. This repository is public and licensed under GPL v3.

## Ground rules

Follow [`.cursor/rules/tradepit-public.mdc`](.cursor/rules/tradepit-public.mdc):

- No secrets, private paths, private IPs/domains, or account IDs in the repo
- Python package/modules: `tradepit` (snake_case)
- Environment variables: `TRADEPIT_*`
- Docker/service names: `tradepit-*`
- Keep external integrations loosely coupled via JSON schemas, WebSockets, or env vars
- New env vars must be added to `.env.example` and documented in `README.md`
- Do not copy proprietary logic from private repositories

Also follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## Development setup

```bash
uv sync
uv run ruff check .
uv run ruff format .
uv run pytest
```

Optional local stack:

```bash
cp .env.example .env
docker compose up --build
```

## Pull requests

1. Start from a GitHub Issue. Use labels `area:*`, `type:*`, and `p0`/`p1`/`p2`
2. Create a focused branch from `main` (`feat/<issue>-<id>-<slug>`)
3. Keep changes small and related
4. Update docs/schemas when contracts or env vars change
5. Ensure CI passes (secret scan, lint/format, tests, Docker build)
6. Fill in the pull request template, including the linked Issue and verifier result
7. A human merges. Do not push to `main`

Milestones: `M0 体制整備`, `M1 ヒートマップ MVP`, `M2 配信接続`.

## Specs and contracts

- Service contracts live in [`schemas/`](schemas/)
- Design notes for upcoming work live in [`docs/specs/`](docs/specs/)
- Start every feature from [`docs/specs/feature-template.md`](docs/specs/feature-template.md)
- Agent operating contract: [`AGENTS.md`](AGENTS.md)
- Feature workflow rules: [`.cursor/rules/tradepit-feature.mdc`](.cursor/rules/tradepit-feature.mdc)
- Runtime / adapters / deps: `tradepit-runtime.mdc`, `tradepit-adapters.mdc`, `tradepit-deps.mdc`
- Prefer `logging` over `print`; wire via `TRADEPIT_LOG_LEVEL`
- Vendor SDKs only under `src/tradepit/integrations/<vendor>/`
