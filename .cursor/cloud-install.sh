#!/usr/bin/env bash
# Idempotent Cloud Agent bootstrap: uv, Python 3.15, locked deps, pytest.
set -euo pipefail

export PATH="${HOME}/.local/bin:${PATH}"

if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/0.13.13/install.sh | sh
  export PATH="${HOME}/.local/bin:${PATH}"
fi

uv python install 3.15
uv sync --locked
uv run pytest
