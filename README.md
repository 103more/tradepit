# tradepit

株式トレーダーの雑談配信用システム（GPL v3）。

Python パッケージは `src/tradepit/`、プロセス境界は Docker サービス `tradepit-*` に分割します。外部連携は環境変数と JSON スキーマ（`schemas/`）経由で疎結合に保ちます。

- 貢献: [CONTRIBUTING.md](CONTRIBUTING.md)
- 行動規範: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- セキュリティ: [SECURITY.md](SECURITY.md)
- 仕様メモ: [docs/specs/](docs/specs/)
- 機能追加ひな型: [docs/specs/feature-template.md](docs/specs/feature-template.md)
- ライセンス／機能制限: [docs/specs/licensing-and-feature-gates.md](docs/specs/licensing-and-feature-gates.md)

## 構成

```text
src/tradepit/          # 共有 Python パッケージ
content/               # 配信向け固定文言（ディスクレーマー等）
services/Dockerfile    # tradepit-* 共通イメージ（uv / non-root）
schemas/               # サービス間の公開 JSON 契約
docs/specs/            # 設計メモ（契約の正は schemas/）
docker-compose.yml
```

| サービス | 役割 |
|---|---|
| `tradepit-api` | HTTP ゲートウェイ（health / chat / disclaimer / OBS コマンド） |
| `tradepit-chat` | チャット連携（現在は `dummy`。将来 Discord / YouTube） |
| `tradepit-obs` | OBS コマンド消費（ポーリング → WebSocket 適用 → ack） |

## 環境変数

すべて `TRADEPIT_` 接頭辞。値は `.env` に置き、テンプレートは `.env.example` を参照してください。`.env` が無くても `docker compose` は起動できます。

| 変数 | 説明 |
|---|---|
| `TRADEPIT_ENV` | 実行環境名（例: `development` / `production`） |
| `TRADEPIT_LOG_LEVEL` | ログレベル（例: `INFO`） |
| `TRADEPIT_HOST` | API バインドホスト |
| `TRADEPIT_PORT` | API バインドポート |
| `TRADEPIT_CHAT_SOURCE` | チャット入力（`dummy` / `discord` / `youtube`。実装済みは `dummy`） |
| `TRADEPIT_API_URL` | chat/obs → api のベース URL |
| `TRADEPIT_CHAT_INTERVAL_SEC` | ダミー送信・OBS ポーリング間隔（秒） |
| `TRADEPIT_YOUTUBE_API_KEY` | YouTube Data API キー（将来用） |
| `TRADEPIT_DISCORD_BOT_TOKEN` | Discord Bot Token（将来用） |
| `TRADEPIT_DISCORD_CHANNEL_ID` | Discord チャンネル ID（将来用） |
| `TRADEPIT_OBS_WS_URL` | OBS WebSocket URL |
| `TRADEPIT_OBS_WS_PASSWORD` | OBS WebSocket パスワード |
| `TRADEPIT_OBS_SCENE` | ソース表示切替に使うシーン名（空なら現在のプログラムシーン） |
| `TRADEPIT_OBS_DISCLAIMER_SOURCE` | ディスクレーマー用 OBS ソース名 |
| `TRADEPIT_DISCLAIMER_PATH` | 文言ファイルパス（空なら `content/disclaimer.md`） |

新しい環境変数を追加する場合は、`.env.example` に空プレースホルダを追加し、この表にも一行追記してください。

## 公開契約（schemas）

- [`schemas/chat_event.schema.json`](schemas/chat_event.schema.json) — `tradepit-chat` → `tradepit-api`
- [`schemas/disclaimer_request.schema.json`](schemas/disclaimer_request.schema.json) — disclaimer show リクエスト
- [`schemas/obs_command.schema.json`](schemas/obs_command.schema.json) — `tradepit-api` → `tradepit-obs`
- [`schemas/obs_command_ack.schema.json`](schemas/obs_command_ack.schema.json) — `tradepit-obs` → ack
- [`schemas/http_error.schema.json`](schemas/http_error.schema.json) — API エラー JSON

## ローカル起動

```bash
cp .env.example .env   # 任意（秘密情報はコミットしない）
docker compose up --build
```

または uv でサービスを別ターミナル起動:

```bash
uv sync
uv run tradepit api
uv run tradepit chat
uv run tradepit obs
```

確認:

```bash
curl http://127.0.0.1:8080/health
curl http://127.0.0.1:8080/v1/chat/events
curl http://127.0.0.1:8080/v1/disclaimer
curl -X POST http://127.0.0.1:8080/v1/disclaimer/show \
  -H "Content-Type: application/json" \
  -d "{\"occasion\":\"stream_start\"}"
curl -X POST http://127.0.0.1:8080/v1/disclaimer/hide \
  -H "Content-Type: application/json" \
  -d "{}"
curl http://127.0.0.1:8080/v1/obs/commands
# 適用後（tradepit-obs が自動 ack）。手動確認例:
curl -X POST http://127.0.0.1:8080/v1/obs/commands/ack \
  -H "Content-Type: application/json" \
  -d "{\"ids\":[\"<command-id>\"]}"
```

`occasion` は `stream_start` / `stream_end` / `lunch_break` です。

### OBS 連携

1. OBS Studio で WebSocket サーバーを有効化
2. シーンにテキストソース（既定名 `Disclaimer`）を配置
3. `.env` に接続情報を設定

```bash
cp .env.example .env
# TRADEPIT_OBS_WS_PASSWORD などを編集

uv run tradepit api
uv run tradepit obs
curl -X POST http://127.0.0.1:8080/v1/disclaimer/show \
  -H "Content-Type: application/json" \
  -d "{\"occasion\":\"stream_start\"}"
```

## 開発チェック

```bash
uv sync
uv run ruff check .
uv run ruff format --check .
uv run pytest
```
