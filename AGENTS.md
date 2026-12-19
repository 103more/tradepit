# TradePit agent constitution

This file is the short operating contract for the Project coordinator and every
subagent. Always-on architecture rules stay in `.cursor/rules/tradepit-*.mdc`.
Role prompts live in `.cursor/agents/`. Repeatable procedures live in
`.cursor/skills/`.

## Source of truth

- Product behavior: `docs/specs/`
- Cross-boundary payloads: `schemas/`
- Work tracking: GitHub Issues and pull requests
- Chat is for direction and review. It is not the spec.

If an Issue, spec, and chat disagree, stop and ask the human. Do not invent
scope.

## Issue-driven work

1. Work from a GitHub Issue. If none exists, open one before coding.
2. One Issue → one branch from `main` → one pull request.
3. Branch names include the Issue number or feature id, for example
   `feat/12-h2-settlement-command`.
4. Do not push to `main`. Do not merge. A human merges after CI is green.
5. Keep the pull request focused. Fill `.github/PULL_REQUEST_TEMPLATE.md`.
6. Label the Issue with `area:*`, `type:*`, and `p0`/`p1`/`p2`. Put MVP work
   on milestone `M1 ヒートマップ MVP`.

## PR and CI watch

The coordinator follows this repository's pull requests and CI.

- On a failed required check (`secret-scan`, `lint-and-test`, `docker-build`),
  delegate a fix on the same PR branch.
- On review comments, delegate a focused follow-up. Do not expand scope.
- Do not merge. A human merges after CI is green.
- Do not start a daily schedule until the Issue backlog is in use.

## Feature order

Follow `docs/specs/feature-template.md`:

`spec` → `schema` → `core` → `api` → `integrations` / overlay → tests → smoke

Do not start API or adapter work while the contract is still moving.
Parallel work is allowed only after the schema for that slice is on `main`.

Delegate by role:

| Work | Agent |
|---|---|
| Specs and acceptance criteria | `spec-author` |
| `schemas/` and `core/` | `schema-core` |
| `/v1` HTTP ports | `api-implementer` |
| Discord, OBS, overlay, workers | `adapter-implementer` |
| Independent verification | `verifier` |
| Public-repo and license review | `security-auditor` |

The coordinator plans and delegates. Implementation agents do not mark their
own work verified.

## Hard constraints

- Public GPL repository. No secrets, private hosts, account IDs, or personal
  filesystem paths.
- Naming: `tradepit` / `TRADEPIT_*` / `tradepit-*`.
- `core/` is sync-only and has no vendor SDKs or SQL.
- Vendor code stays in `src/tradepit/integrations/<vendor>/`.
- 雑談 stays on YouTube + わんコメ. Do not add a default YouTube ingest adapter.
- Discord license fetch and trade commands are not `chat.event`.
- Trade-share fails closed when the monthly license is invalid. Own P&L stays
  allowed.
- HTTP errors use `tradepit.core.http_error.http_error(...)`.
- New `TRADEPIT_*` variables need `config.py`, an empty `.env.example`
  placeholder, and a README line.
- Never copy proprietary logic from private repositories.

## Verification commands

```bash
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

A claim of "done" needs command output, not a file listing. OBS Studio, a real
Discord guild, and overlay visuals need a local or human check.

Use the `smoke-tradepit` skill for runtime smoke, `implement-feature` for a
full feature slice, and `open-pr` when handing work back.

## Cursor Cloud specific instructions

Cloud Agents read this section in addition to the rules above.

- Environment bootstrap is `.cursor/environment.json`. It installs uv, Python
  3.15, runs `uv sync --locked`, then `uv run pytest`.
- Default Cloud checks use dummy chat and local pytest. They do not need OBS
  Studio or a live Discord guild.
- Do not create or commit `.env`. Do not write secrets into Issues, pull
  requests, logs, or Project Context.
- Discord tokens, OBS passwords, and `TRADEPIT_LICENSE_KEY` belong only in
  Cloud Agents Secrets, and only when a Cloud check truly needs them. Prefer
  Runtime Secrets for those values.
- Never put the license signing private key (`*.license_private_key.pem` or
  `scripts/.license_private_key.pem`) in Cloud Secrets, snapshots, or the
  repository. License issuance stays on the operator machine.
- If a check needs OBS, Discord, or a browser overlay on the operator machine,
  stop and hand it to a local agent plus the human.
