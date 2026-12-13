# tradepit

株式トレーダーの雑談配信用システム（GPL v3）。

Python パッケージは `src/tradepit/`、プロセス境界は Docker サービス `tradepit-*` に分割します。外部連携は環境変数と JSON スキーマ（`schemas/`）経由で疎結合に保ちます。

- 貢献: [CONTRIBUTING.md](CONTRIBUTING.md)
- 行動規範: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- セキュリティ: [SECURITY.md](SECURITY.md)
- 仕様メモ: [docs/specs/](docs/specs/)

## 構成

```text
src/tradepit/          # 共有 Python パッケージ
services/Dockerfile    # tradepit-* 共通イメージ（uv / non-root）
schemas/               # サービス間の公開 JSON 契約
docs/specs/            # 設計メモ（契約の正は schemas/）
docker-compose.yml
```

| サービス | 役割 |
|---|---|
| `tradepit-api` | HTTP ゲートウェイ（`/health`, `/v1/chat/events`） |
| `tradepit-chat` | チャット連携（現在は `dummy`。将来 Discord / YouTube） |
| `tradepit-obs` | OBS WebSocket アダプタ |

## 環境変数

すべて `TRADEPIT_` 接頭辞。値は `.env` に置き、テンプレートは `.env.example` を参照してください。`.env` が無くても `docker compose` は起動できます。

| 変数 | 説明 |
|---|---|
| `TRADEPIT_ENV` | 実行環境名（例: `development` / `production`） |
| `TRADEPIT_LOG_LEVEL` | ログレベル（例: `INFO`） |
| `TRADEPIT_HOST` | API バインドホスト |
| `TRADEPIT_PORT` | API バインドポート |
| `TRADEPIT_CHAT_SOURCE` | チャット入力（`dummy` / `discord` / `youtube`。実装済みは `dummy`） |
| `TRADEPIT_API_URL` | chat → api のベース URL |
| `TRADEPIT_CHAT_INTERVAL_SEC` | ダミーイベント送信間隔（秒） |
| `TRADEPIT_YOUTUBE_API_KEY` | YouTube Data API キー（将来用） |
| `TRADEPIT_DISCORD_BOT_TOKEN` | Discord Bot Token（将来用） |
| `TRADEPIT_DISCORD_CHANNEL_ID` | Discord チャンネル ID（将来用） |
| `TRADEPIT_OBS_WS_URL` | OBS WebSocket URL |
| `TRADEPIT_OBS_WS_PASSWORD` | OBS WebSocket パスワード（任意） |

新しい環境変数を追加する場合は、`.env.example` に空プレースホルダを追加し、この表にも一行追記してください。

## 公開契約（schemas）

- [`schemas/chat_event.schema.json`](schemas/chat_event.schema.json) — `tradepit-chat` → `tradepit-api`
- [`schemas/obs_command.schema.json`](schemas/obs_command.schema.json) — `tradepit-api` → `tradepit-obs`

## ローカル起動

```bash
cp .env.example .env   # 任意（秘密情報はコミットしない）
docker compose up --build
```

または uv で API とダミー chat を別ターミナル起動:

```bash
uv sync
uv run tradepit api
uv run tradepit chat
```

確認:

```bash
curl http://127.0.0.1:8080/health
curl http://127.0.0.1:8080/v1/chat/events
```

## 開発チェック

```bash
uv sync
uv run ruff check .
uv run ruff format --check .
uv run pytest
```
