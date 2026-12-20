# 楽天マーケットスピード実現損益 CSV の一括読み込み

Status: **implemented**

## 目標

配信者がマーケットスピード II から出した **実現損益 CSV** を HTTP でアップロードし、配信者本人の確定損益として共有ヒートマップへ載せる。毎回の `!buy` / `!sell` 手入力を減らす。

Issue #44 と、実装前に合意した製品判断に従う。

## トリガー

| 契機 | 振る舞い |
|---|---|
| `POST /v1/settlement/rakuten-csv` に CSV 本体を送る | 前回の CSV 取り込み分だけを消し、今回ファイルを全件として入れ直す |
| 同じファイルを再アップロードする | 取り込み分は置き換わる。件数と合計は二重にならない |
| 視聴者の `!buy` / `!sell` / `!undo` | CSV 置換では消さない |
| `TRADEPIT_OPERATOR_DISPLAY_NAME` が空 | 書き込み拒否（fail-closed）。前回データは残す |
| ライセンス制限モード | 本人 P&L としてアップロードを許可する |

## 入力

- 入口: `POST /v1/settlement/rakuten-csv`
- 本体: CSV バイト列。`Content-Type` は `text/csv` または `application/octet-stream`。JSON ではない
- `Content-Length` 必須。上限 1 MiB。超えたら `400` `invalid_rakuten_csv`
- 文字コード: **UTF-8（BOM 付き可）** を先に試し、失敗したら **CP932**
- 必須ヘッダ（添付サンプルの実列）:
  - `約定日`
  - `コード/ティッカー`
  - `取引`
  - `実現損益(円)`
  - `実現損益(ドル/その他外貨)`
  - `CFD口座`
- その他のサンプル列（`受渡日`、`銘柄名`、`口座区分`、`市場`、`信用区分`、単価・数量・受渡金額など）は読んでよいが集計には使わない
- ヘッダ名の前後空白は無視する

添付サンプルは UTF-8 BOM、37 行、実現損益(円) 合計 **-5740**。フィクスチャは `tests/fixtures/rakuten_realized_pnl_sample.csv`。

## 行の扱い

各データ行は次の順で判定する。

1. **スキップ**（ファイル全体は続行）
   - `コード/ティッカー` が 4 桁数字でない（米国ティッカーなど）
   - `実現損益(円)` が空または `-` で、円の実現損益が無い
   - `実現損益(ドル/その他外貨)` が `-` 以外（外貨建ての実現損益がある）
   - `CFD口座` が `-` 以外
2. **ファイル全体を拒否**（`400`、永続化しない）
   - `取引` が `売埋` / `買埋` 以外
   - `約定日` が `YYYY/MM/DD` または `YYYY-MM-DD` として読めない
   - 円の実現損益が整数として読めない（`+10`、`+1,000`、`-5,320`、`0` は可）
   - 必須ヘッダ欠落、空ファイル、デコード不能
3. **採用**した行だけを `settlement.command` にする

同一内容の重複行は、サンプルどおり **別トレード** として数える。

## 写像

ユーザー訂正どおり、信用の返済方向を決済コマンドへ載せる。

| CSV `取引` | `settlement.command` `action` |
|---|---|
| `売埋` | `buy` |
| `買埋` | `sell` |

- `symbol`: `コード/ティッカー`（4 桁）
- `pnl`: `実現損益(円)` の整数
- `author`: `TRADEPIT_OPERATOR_DISPLAY_NAME` を strip した値
- `timestamp`: その行の約定日 `YYYY-MM-DDT00:00:00Z`
- `id`: `csv-rakuten:{約定日}:{ファイル内行番号}`。この接頭辞の行だけが CSV 取り込み分

セッションキーは各行の **約定日**（`TRADEPIT_SETTLEMENT_SESSION_TZ` の暦日へ変換しない。CSV の日付そのもの）。

## セッションとヒートマップ

- 行は約定日の `settlement_log.session_date` に保存する
- `GET /v1/settlement/snapshot` とオーバーレイは H12 どおり **アクティブセッション（時計上の当日）** だけを返す
- したがって、約定日が当日と一致する取り込み行だけが、いまの共有ヒートマップに出る
- 制限モードの読み出しは H15 どおり、本人 `author` の行だけ

受け入れ確認では、アクティブセッションをサンプルの約定日 `2026-12-18` に合わせる。

## 置換

1 回のアップロードは次を一括で行う。途中失敗時は前回状態を残す。

1. CSV を検証し、採用行のコマンドを組み立てる
2. 既存ログから `id` が `csv-rakuten:` で始まる行を **全日分** 削除する
3. 採用行を各約定日のセッションへ追加する
4. アクティブセッションを再生し直す

視聴者投稿と、接頭辞の無い本人の `!buy` / `!sell` / `!undo` は残す。

## ライセンスと H13

- 制限モードでも、このアップロードは自己 P&L として許可する
- 表示名が空なら `403` `trade_share_restricted`（H15 の fail-closed と同じ）
- 採用行ごとに `TRADEPIT_SETTLEMENT_PNL_MIN` / `MAX` を適用する。1 行でも外れたらファイル全体を `400`
- 一括 CSV には author 単位クールダウンを適用しない。取り込み成功でもクールダウン時計は進めない

## 出力

成功時 `200`。本体は [`schemas/rakuten_csv_import.schema.json`](../../schemas/rakuten_csv_import.schema.json)。

```json
{
  "imported_count": 37,
  "skipped_count": 0,
  "session_date": "2026-12-18",
  "snapshot": {}
}
```

`snapshot` は既存のヒートマップ読みモデル。`session_date` はアクティブセッション。

エラーは既存どおり `tradepit.core.http_error.http_error(...)`。

| 状況 | HTTP | `error` |
|---|---|---|
| CSV 不正 | 400 | `invalid_rakuten_csv` |
| 表示名が空 | 403 | `trade_share_restricted` |
| セッション再生失敗 | 503 | `settlement_unavailable` |

## 置き場

- 契約: `schemas/rakuten_csv_import.schema.json`。保存行は既存 `settlement.command`
- 純関数: `src/tradepit/core/rakuten_realized_pnl_csv.py`（同期、ファイル I/O なし）
- 永続化: `src/tradepit/api/settlement_store.py`（CSV 接頭辞行の置換。SQL は `core/` に置かない）
- HTTP: `src/tradepit/api/` の `POST /v1/settlement/rakuten-csv`
- 新しい `TRADEPIT_*` は追加しない

## 非目標

- オーバーレイ上のファイル選択 UI
- マーケットスピードへの自動ログインや発注
- 約定日セッションを時計上の当日へ付け替えること
- 過去日スナップショットの新しい GET API
- 外貨・CFD 行の円換算
- 視聴者投稿の一括削除
- OBS ブラウザソース上の目視確認（本番環境が整ってからのローカル確認）

## 受け入れ基準

1. 添付サンプル（37 行、実現損益合計 -5740）をアップロードすると、約定日セッション上で `grand_trade_count` が 37、`grand_total_pnl` が -5740 になる
2. 同じ（または別の）CSV を再アップロードすると、前回の CSV 取り込み分は置き換わり、視聴者の `!buy` / `!sell` / `!undo` は残る
3. `売埋` は `buy`、`買埋` は `sell` になる
4. 4 桁でないコード、円以外の実現損益、CFD 行はスキップする
5. `売埋` / `買埋` 以外の `取引` はファイル全体を拒否する
6. 表示名が空なら取り込まない
7. 制限モードでも表示名があれば取り込める
8. 行の損益が H13 上下限の外なら取り込まない。連続アップロードはクールダウンで落ちない

## テスト計画

- core: サンプル 37 行、合計 -5740、写像、スキップ、拒否、UTF-8 BOM、CP932
- API: アップロード、再アップロード置換、視聴者投稿の残存、空の表示名、制限モード、上下限、クールダウン非適用
- セッション時計を `2026-12-18` に固定したスナップショット確認

## スモーク

```bash
uv run tradepit api
# TRADEPIT_OPERATOR_DISPLAY_NAME を設定し、アクティブセッションが約定日と一致する日に:
curl -s -X POST http://127.0.0.1:8080/v1/settlement/rakuten-csv \
  -H "Content-Type: text/csv" \
  --data-binary @tests/fixtures/rakuten_realized_pnl_sample.csv
curl -s http://127.0.0.1:8080/v1/settlement/snapshot
```

OBS 上の見た目は後からのローカル確認とする。

## 関連

- Issue #44
- [`settlement-session.md`](settlement-session.md)
- [`settlement-limits.md`](settlement-limits.md)
- [`own-pnl-only-mode.md`](own-pnl-only-mode.md)
- [`licensing-and-feature-gates.md`](licensing-and-feature-gates.md)
