# 決済セッション／日付切替（H12）

Status: **implemented**

## 目標

ヒートマップ集計の **アクティブセッション** を定義し、日付境界で当日リセットする。配信開始時のクリア方針を固定する。オーバーレイの「本日総合計」は、常にアクティブセッションの集計と一致する。

## セッション境界

- セッションキーは `TRADEPIT_SETTLEMENT_SESSION_TZ`（空なら `Asia/Tokyo`）における **暦日** `YYYY-MM-DD`。
- 境界は当該タイムゾーンの **00:00:00**（その瞬間から新しい日付）。
- 既存の H4 永続化は同じキーで `settlement_log.session_date` を分ける。過去日の行は残し、アクティブセッションの読み出し対象から外す。

## トリガー

| 契機 | 振る舞い |
|---|---|
| API プロセス起動 | 時計上の当日キーでストアを開き、その日のログだけを再生する |
| 稼働中に暦日が変わる | 次の決済書き込みまたは `GET /v1/settlement/snapshot` で新しい日のログを再生し、成功したときだけキーを切り替える。再生に失敗したら日付と集計は前日のまま、`503` `settlement_unavailable` を返す |
| 同一暦日のプロセス再起動 | H4 どおり当日ログを再生する。合計は消えない |
| `POST /v1/disclaimer/show` の `stream_start` | ディスクレーマー表示のみ。決済セッションはクリアしない |
| 同一暦日の 2 本目以降の配信 | 当日累計を維持する（「本日」表示と一致させる） |

プロセスを日付またぎで動かしたままにしても、オーバーレイのポーリング（H8）がスナップショットを取る時点で新しいセッションの合計になる。

## 入出力

- 入力: システム時計、`TRADEPIT_SETTLEMENT_SESSION_TZ`、既存の `settlement.command`
- 出力: `GET /v1/settlement/snapshot` は [`schemas/settlement_snapshot.schema.json`](../../schemas/settlement_snapshot.schema.json) に従う

```json
{
  "session_date": "2026-12-19",
  "snapshot": { "grand_total_pnl": 0, "grand_trade_count": 0, "groups": [], "sectors": [], "symbols": [], "recent_ticker": [] }
}
```

`snapshot` の中身は H3/H5 の集計リードモデルのまま。`session_date` がアクティブセッションキー。オーバーレイは `snapshot` の合計を描画する。

新しい `TRADEPIT_*` は追加しない。日付境界は既存の `TRADEPIT_SETTLEMENT_SESSION_TZ` を使う。

## 置き場

- 契約: `schemas/settlement_snapshot.schema.json`
- 純関数: `src/tradepit/core/settlement_session.py`（タイムゾーン付き暦日。時計 I/O なし）
- 永続化: `src/tradepit/api/settlement_store.py`（キー切替。SQL は `core/` に置かない）
- HTTP: `src/tradepit/api/` のスナップショット取得と決済書き込みの直前でセッションを同期
- オーバーレイ: 既存ポーリングのまま。表示合計は返ってきた `snapshot` に従う

## ライセンス

共有投稿の可否は H6 のまま。セッション切替はライセンス状態を変えない。制限モードでもスナップショット読み取りは可。制限モードの読み出し内容は H15（本人分のみ）に従う。

## 非目標

- 配信開始・終了での自動クリア、手動リセット API
- 取引所の前場／後場セッションや祝日カレンダー
- 過去日ログの削除・アーカイブ UI
- MariaDB 差し替え（H16）、WebSocket（H17）
- OBS ブラウザソース上の目視確認（本番環境が整ってからのローカル確認）

## 受け入れ基準

1. セッション境界（TZ 暦日・00:00）が本ドキュメントに書かれ、単体テストで固定できる
2. 日付が変わったあと、スナップショット合計は新しいセッションのログだけを反映する
3. オーバーレイが読む `GET /v1/settlement/snapshot` の合計がアクティブセッションと一致する
4. `stream_start` ディスクレーマーは当日合計を消さない
5. 同一暦日の再起動では当日合計が残る

## テスト計画

- `session_date_for` の TZ 変換と日付境界
- ストアクロック注入によるキー切替と日次分離
- API: 日付変更後の GET スナップショットが空（または当日分のみ）
- API: `stream_start` 後も当日合計が残る
- オーバーレイ JS が引き続き `/v1/settlement/snapshot` の `snapshot` を描画する

## スモーク

```bash
uv run tradepit api
curl -s http://127.0.0.1:8080/v1/settlement/snapshot
```

OBS ブラウザソースでの日付またぎ表示は、後からのローカル確認とする。

## 関連

- [`sector-heatmap-features.md`](sector-heatmap-features.md)（H12）
- Issue #19
- H4 永続化、H5 スナップショット API、H8 オーバーレイポーリング
