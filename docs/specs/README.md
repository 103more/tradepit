# Specifications

Design notes and interface drafts for TradePit live here.

These documents describe intended behavior. Runtime contracts that services must
honor belong in [`schemas/`](../../schemas/).

## Index

| Spec | Status | Summary |
|---|---|---|
| [architecture-overview.md](architecture-overview.md) | draft | Service boundaries and message flow |
| [feature-template.md](feature-template.md) | template | Checklist for every new feature |
| [github-repo-settings.md](github-repo-settings.md) | checklist | Description / topics / branch protection |

## Conventions

- Prefer public JSON schemas over ad-hoc payloads
- Keep vendor-specific details inside `src/tradepit/integrations/`
- Document every new `TRADEPIT_*` variable in `.env.example` and `README.md`
- Start each feature from [feature-template.md](feature-template.md)
