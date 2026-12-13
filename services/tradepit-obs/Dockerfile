# tradepit-obs — OBS WebSocket command bridge
FROM python:3.14-slim

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src

RUN pip install --no-cache-dir .

ENV TRADEPIT_ENV=production

CMD ["tradepit", "obs"]
