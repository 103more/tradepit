# 決済コマンドの損益上限とクールダウン（H13）

Status: **implemented**

## 目標

視聴者の確定決済投稿について、**1 投稿あたりの損益上下限**と**ユーザー単位クールダウン**を適用し、`TRADEPIT_*` で変更できるようにする。

製品バックログ [`sector-heatmap-features.md`](sector-heatmap-features.md) の入力コマンド節は、損益の整数・投稿あたり上下限（例 ±500,000）・ユーザー単位クールダウンを求めている。H2 は schema / parse までで、上下限とクールダウンは未実装だった。H13 でそれらを入れ、設定可能にする。

## 既定値

| 項目 | 既定 | 根拠 |
|---|---|---|
| 損益下限 | `-500000` | バックログの例 ±500,000 |
| 損益上限 | `500000` | 同上 |
| クールダウン秒 | `5` | バックログに秒数の例が無い。H13 で運用既定として固定する。`0` で無効 |

空の環境変数は上記既定を使う。`.env.example` のプレースホルダは空のままにする。

クールダウン秒の `5` は、製品バックログに数値例が無いための H13 決定である。後から専用の数値が合意されたら、その値で既定を差し替える。

## 環境変数

| 変数 | 意味 |
|---|---|
| `TRADEPIT_SETTLEMENT_PNL_MIN` | 1 投稿あたり損益の下限（整数円）。空なら `-500000` |
| `TRADEPIT_SETTLEMENT_PNL_MAX` | 1 投稿あたり損益の上限（整数円）。空なら `500000` |
| `TRADEPIT_SETTLEMENT_COOLDOWN_SEC` | 同一 `author` の `buy` / `sell` 間隔（秒）。空なら `5`。`0` でクールダウンなし |

`PNL_MIN` が `PNL_MAX` より大きい、またはクールダウンが負、または数値でない場合は API 起動時に失敗する。クールダウンの `nan` / `inf` / `Infinity` / `1e309` など非有限値も起動時に拒否する。`PNL_MIN` / `PNL_MAX` は整数として読むため、同じ非有限トークンも起動時に失敗する。

## 振る舞い

- 対象経路: `POST /v1/settlement/commands` と `POST /v1/settlement/commands/parse`。Discord ingest（H11）と H9 テスト投稿も同じ API を通る。
- `settlement.command` の JSON schema は整数 `pnl` のまま。上下限は実行時設定であり、schema に固定値を書かない。
- `buy` / `sell` の `pnl` が `[PNL_MIN, PNL_MAX]` の外なら保存せず `400` `invalid_settlement_command`。
- クールダウンは `author` 単位。対象は成功した `buy` / `sell` のみ。`!undo` はクールダウンを開始せず、クールダウン中でも受け付ける（誤投稿の取り消しを止めない）。
- クールダウン中の `buy` / `sell` は保存せず `429` `settlement_cooldown`。
- 同一 `id` の再送は既存どおり冪等（`200` / `stored: false`）。クールダウンでは落とさない。
- ライセンス制限で `403` になった投稿はクールダウンを開始しない。
- クールダウン状態は API プロセス内メモリ。再起動で消える。セッション日付切替（H12）では消さない。
- 拒否した投稿は集計・永続化しない。

HTTP エラー本体は既存どおり `tradepit.core.http_error.http_error(...)`。

## 置き場

- 純関数: `src/tradepit/core/settlement_limits.py`（上下限判定、クールダウン残秒。時計 I/O なし）
- 設定: `src/tradepit/config.py`
- HTTP とプロセス内クールダウン時計: `src/tradepit/api/`
- Discord アダプタは従来どおり API に POST するだけ。制限の再実装はしない

## ライセンス

共有投稿の可否は H6 のまま。上下限とクールダウンはライセンス状態を変えない。制限モードでも、許可された本人投稿には同じ上下限とクールダウンがかかる。

## 非目標

- schema への min/max 固定
- クールダウンの永続化、ユーザー ID（表示名以外）での識別
- オーバーレイ上の残り秒表示
- YouTube ingest
- OBS ブラウザソース上の目視確認（本番環境が整ってからのローカル確認）

## 受け入れ基準

1. 新しい `TRADEPIT_*` が `config.py`、空の `.env.example`、README にある
2. 環境変数未設定時、損益は ±500,000、クールダウンは 5 秒
3. 上下限外の `buy` / `sell` は `400` で集計が変わらない
4. 同一 author の連続 `buy` / `sell` はクールダウン中 `429`。別 author は独立
5. `!undo` は直前の自分の `buy` / `sell` 直後でも成功する
6. 環境変数で上下限と秒数を変えられる。クールダウン `0` で連続投稿できる

## テスト計画

- core: 境界値（ちょうど上下限は許可、±1 は拒否）、クールダウン残秒、`0` 秒は常に許可
- `load_settings`: 空文字は既定、明示値の読み取り、不正値
- API: 上限超過 `400`、クールダウン `429`、undo 許可、設定変更、冪等再送

## スモーク

```bash
uv run tradepit api
curl -s -X POST http://127.0.0.1:8080/v1/settlement/commands/parse \
  -H "Content-Type: application/json" \
  -d '{"text":"!buy 7203 500001","author":"demo"}'
# 期待: 400 invalid_settlement_command

curl -s -X POST http://127.0.0.1:8080/v1/settlement/commands/parse \
  -H "Content-Type: application/json" \
  -d '{"text":"!buy 7203 1000","author":"demo"}'
# 直後にもう一度同じ author で buy → 429 settlement_cooldown
```

ライセンス無効時は `TRADEPIT_OPERATOR_DISPLAY_NAME` と一致する `author` で確認する。

## 関連

- [`sector-heatmap-features.md`](sector-heatmap-features.md)（H13）
- Issue #20
- H2 決済コマンド契約、H5 投稿 API、H6 ライセンス、H11 Discord ingest
