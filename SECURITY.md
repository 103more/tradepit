# Security Policy

## Supported versions

| Version | Supported |
|---|---|
| `0.1.x` (main) | Yes |

## Reporting a vulnerability

Do **not** open a public GitHub Issue for security reports.

Please email the maintainer at `dev@103more.biz` with:

- a short description of the issue
- steps to reproduce (PoC if available)
- affected version / commit
- impact assessment if known

We aim to acknowledge reports within 7 days and to share a remediation plan or status update within 14 days when feasible.

## Scope notes

- Never commit secrets, API keys, or private endpoints into this public repository.
- Configuration belongs in `.env` (local only). Use `.env.example` for empty placeholders.
- Cloud Agents must receive Discord, OBS, and license runtime secrets only through Cloud Agents Secrets, never through git.
- The license signing private key stays off Cloud Agents and out of the repository.
- Integration adapters must stay loosely coupled; do not embed proprietary trading logic or private credentials.
