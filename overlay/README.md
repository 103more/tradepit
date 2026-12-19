# OBS セクターヒートマップ オーバーレイ（H7）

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
3. URL: `http://127.0.0.1:8080/v1/overlay/`（ホスト・ポートは `TRADEPIT_HOST` / `TRADEPIT_PORT` に合わせる）
4. 幅 **1920**、高さ **1080**
5. 「カスタム CSS」は不要（ページ側で `background: transparent`）
6. 必要なら「シャッター無しでリフレッシュ」を有効化（H8 でポーリング追加予定）

## データ

起動時に **1回** `GET /v1/settlement/snapshot` を取得します。API に繋がらない場合（`file://` で開いたプレビューなど）は内蔵デモデータでレイアウトを表示します。

**H8（#15）** で同一 URL の定期ポーリング（または将来 WebSocket）を追加し、投稿のたびに自動更新します。

## ローカル確認（API あり）

```bash
uv run tradepit api
curl -s http://127.0.0.1:8080/v1/overlay/ | head
curl -s http://127.0.0.1:8080/v1/settlement/snapshot
```

ブラウザで `http://127.0.0.1:8080/v1/overlay/` を開き、右パネル・ティッカー・ツリーマップが表示されることを確認します。