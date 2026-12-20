# Shared image for tradepit-* services (uv + non-root).
FROM python:3.15-slim-trixie

COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /uvx /bin/

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_DEV=1 \
    PATH="/app/.venv/bin:$PATH" \
    TRADEPIT_ENV=production

RUN groupadd --system tradepit \
    && useradd --system --gid tradepit --home-dir /app --shell /usr/sbin/nologin tradepit

COPY --chown=tradepit:tradepit pyproject.toml uv.lock README.md LICENSE ./
COPY --chown=tradepit:tradepit src ./src
COPY --chown=tradepit:tradepit content ./content
COPY --chown=tradepit:tradepit overlay ./overlay

RUN uv sync --frozen --no-dev \
    && chown -R tradepit:tradepit /app

USER tradepit

ARG TRADEPIT_SERVICE=api
ENV TRADEPIT_SERVICE=${TRADEPIT_SERVICE}

# API listens on this port; workers ignore it.
ENV TRADEPIT_HOST=0.0.0.0 \
    TRADEPIT_PORT=8080

EXPOSE 8080

CMD ["sh", "-c", "exec tradepit \"$TRADEPIT_SERVICE\""]
