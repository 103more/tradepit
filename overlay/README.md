# OBS セクターヒートマップ オーバーレイ（H7 / H8 / H9）

1920×1080・透過背景のブラウザソース用 HTML です。CDN は使いません（`index.html` + `app.js` + `styles.css` のみ）。

## 領域構成

| 領域 | サイズ | 内容 |
|---|---|---|
| 左 | 1476×914 | 3階層 Squarified ツリーマップ（面積＝件数、色＝累計損益） |
| 右 | 444×914 | 本日総合計、5分野、業種・銘柄ランキング |
| 下 | 1920×166 | 直近決済ティッカー |

## OBS での設定

1. API を起動: `uv run tradepit api`
2. OBS で **ブラウザ** ソースを追加
3. URL: `http://127.0.0.1:8080/` または `http://127.0.0.1:8080/v1/overlay/`（ホスト・ポートは `TRADEPIT_HOST` / `TRADEPIT_PORT` に合わせる）
4. 幅 **1920**、高さ **1080**
5. 「カスタム CSS」は不要（ページ側で `background: transparent`）
6. 「シャッター無しでリフレッシュ」は任意（ページ自身がポーリングするため必須ではない）

## データ

起動時および **3 秒ごと**（既定）に `GET /v1/settlement/snapshot` を取得します。間隔は URL クエリで変更できます。表示する合計は応答の `snapshot` で、アクティブセッション（`session_date`、`TRADEPIT_SETTLEMENT_SESSION_TZ` の暦日）の集計です。日付が変わると次のポーリングで新しいセッションの合計になります。配信開始（ディスクレーマー `stream_start`）ではクリアしません。制限モード（H15）では同じオーバーレイが本人分だけの自己収支を描画し、他者の共有集計では更新しません。

| クエリ | 意味 |
|---|---|
| `poll_sec` | ポーリング間隔（秒）。1〜120。省略時は **3** |
| `demo` | `1` / `true` / `yes` のときテスト投稿パネルを表示。OBS 本番 URL では付けない |

例: `http://127.0.0.1:8080/v1/overlay/?poll_sec=5`

API に初回だけ繋がらない場合（`file://` プレビューなど）は内蔵デモデータを表示します。以降のポーリング失敗時は直前の成功表示を維持します。WebSocket プッシュは将来のバックログ（H17）です。

## テスト投稿（H9・チャット不要）

Discord / YouTube チャットなしで決済を投入できます。新しい隠し経路は使わず、既存の決済 API を呼びます。テスト投稿は `chat.event` を経由しません。

ライセンス連動は H6 と同じです。

- `trade_share_allowed` が true → 任意の `author` で共有集計に載る
- 制限モード → `author` が `TRADEPIT_OPERATOR_DISPLAY_NAME` と一致するときだけ保存。それ以外は `403` / `trade_share_restricted`
- 制限モードで表示名が空 → すべての書き込みを拒否

### API

```bash
uv run tradepit api
# ライセンス有効、または author を TRADEPIT_OPERATOR_DISPLAY_NAME に合わせる
curl -X POST http://127.0.0.1:8080/v1/settlement/commands/parse \
  -H "Content-Type: application/json" \
  -d "{\"text\":\"!buy 7203 1000\",\"author\":\"demo\"}"
curl -s http://127.0.0.1:8080/v1/settlement/snapshot
```

JSON 契約で送る場合は `POST /v1/settlement/commands` も使えます。

### オーバーレイのボタン

ブラウザで次を開きます（OBS 本番ソースには使わない）。

`http://127.0.0.1:8080/v1/overlay/?demo=1`

パネルから `!buy` / `!sell` / `!undo` を送ると、ポーリングなしでも直後のスナップショットでツリーマップ・ランキング・ティッカーが更新されます。制限モードではステータスに `trade_share_restricted` が出ます。

## ローカル確認（API あり）

```bash
uv run tradepit api
curl -s http://127.0.0.1:8080/ | head
curl -s http://127.0.0.1:8080/v1/overlay/ | head
curl -s http://127.0.0.1:8080/v1/settlement/snapshot
```

ブラウザで `http://127.0.0.1:8080/` または `http://127.0.0.1:8080/v1/overlay/` を開き、右パネル・ティッカー・ツリーマップが表示されることを確認します。