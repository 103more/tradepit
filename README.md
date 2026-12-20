# tradepit

株式トレーダーの雑談配信用システム（GPL v3）。

Python パッケージは `src/tradepit/`、プロセス境界は Docker サービス `tradepit-*` に分割します。外部連携は環境変数と JSON スキーマ（`schemas/`）経由で疎結合に保ちます。

- 貢献: [CONTRIBUTING.md](CONTRIBUTING.md)
- 行動規範: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- セキュリティ: [SECURITY.md](SECURITY.md)
- 仕様メモ: [docs/specs/](docs/specs/)
- 機能追加ひな型: [docs/specs/feature-template.md](docs/specs/feature-template.md)
- ライセンス／機能制限: [docs/specs/licensing-and-feature-gates.md](docs/specs/licensing-and-feature-gates.md)
- エージェント運用: [AGENTS.md](AGENTS.md)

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
| `TRADEPIT_CHAT_SOURCE` | `dummy`（煙テスト）/ `discord`（ライセンス取得＋トレードコマンド）/ `youtube`（未実装） |
| `TRADEPIT_API_URL` | chat/obs → api のベース URL |
| `TRADEPIT_CHAT_INTERVAL_SEC` | ダミー送信・OBS / Discord ポーリング間隔（秒） |
| `TRADEPIT_YOUTUBE_API_KEY` | YouTube Data API キー（任意・デフォルト未使用） |
| `TRADEPIT_DISCORD_BOT_TOKEN` | Discord Bot Token |
| `TRADEPIT_DISCORD_CHANNEL_ID` | 配信者 Discord のトレードコマンドチャンネル ID |
| `TRADEPIT_DISCORD_LICENSE_CHANNEL_ID` | プロジェクト Discord ②（月次キー）チャンネル ID |
| `TRADEPIT_DISCORD_GUILD_ID` | コマンド role 判定用ギルド ID |
| `TRADEPIT_DISCORD_COMMAND_ROLE_ID` | コマンド許可 role（空なら role チェックなし） |
| `TRADEPIT_LICENSE_KEY` | 月次ライセンス（Discord 未設定時のフォールバック） |
| `TRADEPIT_LICENSE_PUBLIC_KEY_PATH` | 公開鍵 PEM（空なら `content/license_public_key.pem`） |
| `TRADEPIT_LICENSE_REFRESH_SEC` | Discord ② 再取得間隔（秒、既定 21600） |
| `TRADEPIT_OBS_WS_URL` | OBS WebSocket URL（ローカル既定 `ws://127.0.0.1:4455`。`docker compose` では未設定時 `ws://host.docker.internal:4455`） |
| `TRADEPIT_OBS_WS_PASSWORD` | OBS WebSocket パスワード |
| `TRADEPIT_OBS_SCENE` | ソース表示切替に使うシーン名（空なら現在のプログラムシーン） |
| `TRADEPIT_OBS_DISCLAIMER_SOURCE` | ディスクレーマー用 OBS ソース名 |
| `TRADEPIT_DISCLAIMER_PATH` | 文言ファイルパス（空なら `content/disclaimer.md`） |
| `TRADEPIT_SETTLEMENT_DB_PATH` | 決済ログ SQLite パス（空なら `var/settlement/session.sqlite`） |
| `TRADEPIT_SETTLEMENT_SESSION_TZ` | 当日セッションの日付境界タイムゾーン（空なら `Asia/Tokyo`） |
| `TRADEPIT_OPERATOR_DISPLAY_NAME` | 配信者本人の決済コマンド `author` 照合用表示名（制限モードで自分の P&amp;L のみ許可） |
| `TRADEPIT_SETTLEMENT_PNL_MIN` | 決済 1 投稿あたり損益の下限（空なら `-500000`） |
| `TRADEPIT_SETTLEMENT_PNL_MAX` | 決済 1 投稿あたり損益の上限（空なら `500000`） |
| `TRADEPIT_SETTLEMENT_COOLDOWN_SEC` | 同一 author の buy/sell 間隔秒（空なら `5`、`0` で無効） |

新しい環境変数を追加する場合は、`.env.example` に空プレースホルダを追加し、この表にも一行追記してください。

### Cloud Agents の秘密情報

Discord トークン、OBS パスワード、`TRADEPIT_LICENSE_KEY` はリポジトリに置かず、必要なときだけ Cloud Agents の Secrets に入れます。可能なら Runtime Secret にします。ライセンス署名用の秘密鍵は Cloud に置きません。詳細は [AGENTS.md](AGENTS.md) を参照してください。

## 公開契約（schemas）

- [`schemas/chat_event.schema.json`](schemas/chat_event.schema.json) — `tradepit-chat` → `tradepit-api`
- [`schemas/disclaimer_request.schema.json`](schemas/disclaimer_request.schema.json) — disclaimer show リクエスト
- [`schemas/obs_command.schema.json`](schemas/obs_command.schema.json) — `tradepit-api` → `tradepit-obs`
- [`schemas/obs_command_ack.schema.json`](schemas/obs_command_ack.schema.json) — `tradepit-obs` → ack
- [`schemas/http_error.schema.json`](schemas/http_error.schema.json) — API エラー JSON
- [`schemas/license_token.schema.json`](schemas/license_token.schema.json) — 月次ライセンス claims
- [`schemas/settlement_command.schema.json`](schemas/settlement_command.schema.json) — 決済コマンド `settlement.command`
- [`schemas/settlement_snapshot.schema.json`](schemas/settlement_snapshot.schema.json) — `GET /v1/settlement/snapshot`（`session_date` + 当日集計）
- [`schemas/rakuten_csv_import.schema.json`](schemas/rakuten_csv_import.schema.json) — `POST /v1/settlement/rakuten-csv` の成功応答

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
curl http://127.0.0.1:8080/v1/license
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
curl http://127.0.0.1:8080/v1/settlement/snapshot
# 応答は session_date（TRADEPIT_SETTLEMENT_SESSION_TZ の暦日）と snapshot。日付が変わると snapshot は新しいセッション分だけになる。
# ライセンス制限時は TRADEPIT_OPERATOR_DISPLAY_NAME と一致する本人分だけの集計になる。
curl http://127.0.0.1:8080/
curl http://127.0.0.1:8080/v1/overlay/
curl -X POST http://127.0.0.1:8080/v1/settlement/commands/parse \
  -H "Content-Type: application/json" \
  -d "{\"text\":\"!buy 7203 1000\",\"author\":\"demo\"}"
# 楽天実現損益 CSV（TRADEPIT_OPERATOR_DISPLAY_NAME 必須。詳細は docs/specs/rakuten-realized-pnl-csv.md）
curl -X POST http://127.0.0.1:8080/v1/settlement/rakuten-csv \
  -H "Content-Type: text/csv" \
  --data-binary @tests/fixtures/rakuten_realized_pnl_sample.csv
```

`occasion` は `stream_start` / `stream_end` / `lunch_break` です。

ブラウザで `http://127.0.0.1:8080/` または `http://127.0.0.1:8080/v1/overlay/` を開くとヒートマップが返ります。Docker イメージは `overlay/` を同梱します。ヒートマップが出ないときは `tradepit-api` のログで `overlay root=` と `overlay missing`（status / path / error）を確認してください。トークンやパスワードはログに出ません。

### OBS 連携

1. OBS Studio で WebSocket サーバーを有効化（既定ポート `4455`）
2. シーンにテキストソース（既定名 `Disclaimer`）を配置
3. `.env` に接続情報を設定。認証を有効にしている場合は `TRADEPIT_OBS_WS_PASSWORD` を OBS のパスワードと一致させる
4. `docker compose` で動かす場合、コンテナはホストの OBS へ `host.docker.internal` 経由で接続する。Linux では compose が `extra_hosts: host-gateway` を付与する。OBS を止めたまま `uv run tradepit obs` すると接続エラーになる

```bash
cp .env.example .env
# TRADEPIT_OBS_WS_PASSWORD などを編集

uv run tradepit api
uv run tradepit obs
curl -X POST http://127.0.0.1:8080/v1/disclaimer/show \
  -H "Content-Type: application/json" \
  -d "{\"occasion\":\"stream_start\"}"
```

### ライセンス発行（運営者）

秘密鍵はリポジトリに入れないでください（例: `scripts/.license_private_key.pem`）。

```bash
export TRADEPIT_LICENSE_PRIVATE_KEY_PATH=scripts/.license_private_key.pem
uv run python scripts/issue_license.py
# 出力を Discord チャンネル②へ投稿
```

ローカル検証（Discord なし）:

```bash
# issue_license.py のトークン行だけを TRADEPIT_LICENSE_KEY に設定
uv run tradepit api
curl http://127.0.0.1:8080/v1/license
TRADEPIT_CHAT_SOURCE=discord uv run tradepit chat
```

トレードコマンド例（ライセンス有効時）: `!trade show Disclaimer` / `!trade hide Disclaimer` / `!trade text Board hello`

### 銘柄マスタ生成（H14）

JPX の東証上場銘柄一覧を CSV に書き出し、そのパスを渡します。ダウンロードした JPX ファイルはコミットしません。詳細は [docs/specs/stock-master-generation.md](docs/specs/stock-master-generation.md) を参照してください。

```bash
uv run python scripts/generate_stock_master.py --csv path/to/jpx.csv
# 出力先を変える場合:
uv run python scripts/generate_stock_master.py \
  --csv path/to/jpx.csv \
  --out content/stock_master.json
```

動作確認用の小さな CSV は `tests/fixtures/jpx_listed_issues_sample.csv` です。

## 開発チェック

```bash
uv sync
uv run ruff check .
uv run ruff format --check .
uv run pytest
```
