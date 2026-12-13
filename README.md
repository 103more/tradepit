# tradepit

株式トレーダーの雑談配信用システム（GPL v3）。

Python パッケージは `src/tradepit/`、プロセス境界は Docker サービス `tradepit-*` に分割します。外部連携は環境変数と JSON スキーマ（`schemas/`）経由で疎結合に保ちます。

## 構成

```text
src/tradepit/          # 共有 Python パッケージ
services/tradepit-*/   # 各サービスの Dockerfile
schemas/               # サービス間の公開 JSON 契約
docker-compose.yml
```

| サービス | 役割 |
|---|---|
| `tradepit-api` | HTTP / WebSocket ゲートウェイ |
| `tradepit-chat` | チャット連携（例: YouTube） |
| `tradepit-obs` | OBS WebSocket アダプタ |

## 環境変数

すべて `TRADEPIT_` 接頭辞。値は `.env` に置き、テンプレートは `.env.example` を参照してください。

| 変数 | 説明 |
|---|---|
| `TRADEPIT_ENV` | 実行環境名（例: `development` / `production`） |
| `TRADEPIT_LOG_LEVEL` | ログレベル（例: `INFO`） |
| `TRADEPIT_HOST` | API バインドホスト |
| `TRADEPIT_PORT` | API バインドポート |
| `TRADEPIT_YOUTUBE_API_KEY` | YouTube Data API キー（任意） |
| `TRADEPIT_OBS_WS_URL` | OBS WebSocket URL |
| `TRADEPIT_OBS_WS_PASSWORD` | OBS WebSocket パスワード（任意） |

新しい環境変数を追加する場合は、`.env.example` に空プレースホルダを追加し、この表にも一行追記してください。

## 公開契約（schemas）

- [`schemas/chat_event.schema.json`](schemas/chat_event.schema.json) — `tradepit-chat` → `tradepit-api`
- [`schemas/obs_command.schema.json`](schemas/obs_command.schema.json) — `tradepit-api` → `tradepit-obs`

## ローカル起動

```bash
cp .env.example .env
# .env を編集（秘密情報はコミットしない）

docker compose up --build
```

パッケージを直接動かす場合:

```bash
pip install -e .
tradepit api    # または chat / obs
# あるいは: python -m tradepit api
```
