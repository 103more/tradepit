# 自分の収支のみモード（H15）

Status: **implemented**

## 目標

ライセンスが制限モードのとき、共有ヒートマップの更新を止め、配信者本人の自己収支経路だけを残す。

製品バックログ [`sector-heatmap-features.md`](sector-heatmap-features.md) の H15 は「共有ヒートマップ更新停止、自己報告用の別表示または手動のみ」と書く。本スライスは **別表示** を採る。同じ OBS オーバーレイが、制限モードでは本人分だけの集計を描画する。手動のみ（オーバーレイを凍結して API 記録だけ残す）は採らない。

Issue #22 の受け入れ（共有オーバーレイが他者から更新されない／配信者は自分の結果を記録できる）と、[`licensing-and-feature-gates.md`](licensing-and-feature-gates.md) の「制限モードでは他者由来の共有オーバーレイを止め、自己 P&amp;L 表示は許可」と一致する。

## トリガー

| 契機 | 振る舞い |
|---|---|
| `trade_share_allowed` が true | 従来どおりセッション全体の共有集計を返す |
| 制限モードかつ `TRADEPIT_OPERATOR_DISPLAY_NAME` が設定済み | スナップショットは本人 `author` のコマンドだけを再生する |
| 制限モードかつ表示名が空 | 書き込みは H6 どおり全拒否。読み出し集計は空（fail-closed） |
| 稼働中に有効 → 制限へ落ちる | 次の `GET /v1/settlement/snapshot` と投稿応答から他者分が消える。永続ログは消さない |
| 制限 → 有効に戻る | 次の読み出しから共有集計に戻る |

H6 の書き込みゲートはそのまま。他者の新規投稿は保存されない。H15 は **読み出しとオーバーレイ表示** を制限モード向けに切り替える。ライセンス有効中に保存された他者分はログに残るが、制限中の共有オーバーレイには出さない。

## 入出力

- 入力: 既存の license 状態、`TRADEPIT_OPERATOR_DISPLAY_NAME`、当日セッションの `settlement.command` ログ
- 出力: 既存の [`schemas/settlement_snapshot.schema.json`](../../schemas/settlement_snapshot.schema.json)。形は変えない。制限モードでは中身が本人分だけになる
- オーバーレイは従来どおり `GET /v1/settlement/snapshot` をポーリングし、返ってきた `snapshot` を描画する

`author` 照合は H6 と同じく、設定値とコマンド `author` を strip した完全一致。

新しい `TRADEPIT_*` は追加しない。

## 置き場

- 純関数: `src/tradepit/core/own_pnl.py`（本人照合とコマンド抽出。I/O なし）
- HTTP / 再生: `src/tradepit/api/` が制限モード時に本人分だけを集計して返す
- オーバーレイ: 既存ポーリング。表示は API が返したスナップショットに従う

## 非目標

- 手動のみモード（オーバーレイ凍結）
- 本人専用の別 HTML ページ
- 過去の他者ログの削除
- スナップショット schema への license フィールド追加
- OBS ブラウザソース上の目視確認（本番環境が整ってからのローカル確認）

## 受け入れ基準

1. 制限モードで他者の投稿はヒートマップに載らず、共有オーバーレイも他者分で更新されない
2. 制限モードでも配信者本人は自分の決済を記録でき、スナップショットとオーバーレイがその自己収支を示す
3. ライセンス有効中に他者分が保存されていても、制限に落ちたあとのスナップショットは本人分だけになる
4. 表示名が空の制限モードでは、読み出し集計も空になる
5. ライセンスが再び有効になると、共有集計が戻る

## テスト計画

- core: 本人照合、空の表示名、本人以外の除外
- API: 制限中の他者投稿は 403 のままスナップショット不変
- API: 制限中の本人投稿はスナップショットを更新する
- API: 有効中に他者と本人が投稿したあと制限へ落とすと、GET は本人分だけ
- API: 制限から有効へ戻すと共有合計が戻る
- オーバーレイ JS が引き続き `/v1/settlement/snapshot` の `snapshot` を描画する

## スモーク

```bash
uv run tradepit api
curl -s http://127.0.0.1:8080/v1/license
curl -s http://127.0.0.1:8080/v1/settlement/snapshot
```

OBS ブラウザソースでの制限モード表示は、後からのローカル確認とする。

## 関連

- [`sector-heatmap-features.md`](sector-heatmap-features.md)（H15）
- [`licensing-and-feature-gates.md`](licensing-and-feature-gates.md)
- Issue #22
- H6 書き込みゲート、H7/H8 オーバーレイ
