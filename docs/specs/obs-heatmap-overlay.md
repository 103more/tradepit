# OBS ヒートマップ オーバーレイ（H7 / H8）

Status: **implemented**（静的 UI + API 配信 + スナップショットポーリング）

## 目標

Gemini サンプル相当の **単一 HTML + Vanilla JS** オーバーレイを、OBS ブラウザソース（1920×1080・透過）で表示できるようにする。決済投稿後もブラウザソースの再読み込みなしで集計が追従する。

## スコープ

- `overlay/` 静的ファイル（CDN なし）
- `GET /` および `GET /v1/overlay/*` による API からの配信（stdlib HTTP）
- Docker イメージは `overlay/` を `/app/overlay` に同梱する
- 起動時および **定期** の `GET /v1/settlement/snapshot` 読み込み（同一オリジン相対 URL）
- 制限モード（H15）では同じポーリングのまま、API が返す本人分だけのスナップショットを描画する。表示合計はアクティブセッションの `snapshot`（H12: [`settlement-session.md`](settlement-session.md)）
- 右サイドランキング・下部ティッカー・左ツリーマップ
- ポーリング間隔: クエリ `?poll_sec=`（秒、1〜120、省略時 **3 秒**）

## H17 バックログ

- WebSocket プッシュ（P2。H8 はポーリングのみ）

## 受け入れ基準

1. `http://127.0.0.1:8080/` と `http://127.0.0.1:8080/v1/overlay/` が 200 で `index.html` を返す
2. ページが 1920×1080・透過背景で、仕様どおり 3 領域に分割される
3. スナップショット JSON（`snapshot` ラッパー）からツリーマップ・ランキング・ティッカーを描画
4. API オフライン時（初回のみ）はデモデータで落ちずプレビューできる
5. API 稼働中にテスト決済を POST したあと、OBS 再読み込みなしで表示が数秒以内に更新される
6. ポーリング中の一時的な取得失敗では、直前に成功したスナップショット表示を維持する

## スモーク

```bash
uv run tradepit api
curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8080/
curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8080/v1/overlay/
curl -s http://127.0.0.1:8080/v1/settlement/snapshot | head
# 任意: 間隔 5 秒
# http://127.0.0.1:8080/v1/overlay/?poll_sec=5
```

OBS: ブラウザソース URL を上記 `/v1/overlay/`、解像度 1920×1080。

## 関連

- [`sector-heatmap-features.md`](sector-heatmap-features.md)（画面構成）
- Issue #14（H7）、#15（H8）