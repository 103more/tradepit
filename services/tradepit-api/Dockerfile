# tradepit-api — HTTP / WebSocket gateway
FROM python:3.14-slim

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src

RUN pip install --no-cache-dir .

ENV TRADEPIT_ENV=production
ENV TRADEPIT_HOST=0.0.0.0
ENV TRADEPIT_PORT=8080

EXPOSE 8080

CMD ["tradepit", "api"]
