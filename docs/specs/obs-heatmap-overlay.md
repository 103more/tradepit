# OBS ヒートマップ オーバーレイ（H7）

Status: **implemented**（静的 UI + API 配信。ライブ更新は H8）

## 目標

Gemini サンプル相当の **単一 HTML + Vanilla JS** オーバーレイを、OBS ブラウザソース（1920×1080・透過）で表示できるようにする。

## スコープ（H7）

- `overlay/` 静的ファイル（CDN なし）
- `GET /v1/overlay/*` による API からの配信（stdlib HTTP）
- 起動時 1 回の `GET /v1/settlement/snapshot` 読み込み（レイアウト実証）
- 右サイドランキング・下部ティッカー・左ツリーマップ

## H8 に委譲

- スナップショットの **定期ポーリング**（間隔・バックオフ・エラー表示）
- 将来の WebSocket プッシュ（H17 バックログ）

## 受け入れ基準

1. `http://127.0.0.1:8080/v1/overlay/` が 200 で `index.html` を返す
2. ページが 1920×1080・透過背景で、仕様どおり 3 領域に分割される
3. スナップショット JSON（`snapshot` ラッパー）からツリーマップ・ランキング・ティッカーを描画
4. API オフライン時はデモデータで落ちずプレビューできる

## スモーク

```bash
uv run tradepit api
curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8080/v1/overlay/
curl -s http://127.0.0.1:8080/v1/settlement/snapshot | head
```

OBS: ブラウザソース URL を上記 `/v1/overlay/`、解像度 1920×1080。

## 関連

- [`sector-heatmap-features.md`](sector-heatmap-features.md)（画面構成）
- Issue #14（H7）、#15（H8）