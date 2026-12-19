# 銘柄マスタ生成スクリプト（H14）

Status: **implemented**

## 目標

運営者が用意した **JPX 上場銘柄 CSV** から、H1 読み込み器が読める `stock_master.json` を生成する。

製品バックログ [`sector-heatmap-features.md`](sector-heatmap-features.md) の H1 は初期 JSON を置き、H14 で JPX CSV からの生成を足す。Issue #21 の受け入れは、スクリプトの文書化、H1 読み込み、秘密情報・個人パスを置かないこと。

## トリガー

- 運営者が東証上場銘柄一覧を更新したいとき
- 同梱の初期マスタ（少数の公開銘柄）を、より広い一覧に差し替えたいとき

## 入力

- 運営者が渡す CSV パス。リポジトリに JPX のダウンロードファイルは置かない。
- JPX の公式配布は Excel（東証上場銘柄一覧）である。運営者が CSV に書き出したファイルを入力にする。スクリプトは Excel を直接読まない。
- 想定ヘッダー（JPX `data_j` 相当）:
  - 必須: `コード`, `銘柄名`, `33業種区分`
  - 任意: `市場・商品区分`（ETF / REIT 判定に使う）
- 文字コード: UTF-8（BOM 可）または CP932。`--encoding` で明示できる。
- パスはコマンドライン引数のみ。個人のファイルシステムパスや秘密情報は埋め込まない。

## 出力

H1 と同じ JSON:

```json
{
  "version": 1,
  "stocks": {
    "7203": {
      "name": "トヨタ自動車",
      "sector": "輸送用機器",
      "group": "景気敏感・外需"
    }
  }
}
```

- `sector` は東証33業種名。ETF は `ETF`。REIT 等で業種が空のときは `不動産業`。
- `group` は次の対応で付ける。

| 5分野 | 東証33業種 |
|---|---|
| 景気敏感・外需 | 鉱業, 繊維製品, パルプ・紙, 化学, 石油・石炭製品, ゴム製品, ガラス・土石製品, 鉄鋼, 非鉄金属, 金属製品, 機械, 輸送用機器, 精密機器, 卸売業, 海運業, 空運業 |
| 金融・金利敏感 | 銀行業, 証券、商品先物取引業, 保険業, その他金融業, 不動産業 |
| 内需・ディフェンシブ | 水産・農林業, 建設業, 食料品, 医薬品, 電気・ガス業, 陸運業, 倉庫・運輸関連業, 小売業 |
| 成長・情報通信 | 電気機器, その他製品, 情報・通信業, サービス業 |
| ETF | 市場・商品区分が ETF / ETN の行 |

H1 読み込み器は4桁数字コードだけを扱う。英字入りコード（例: `130A`）や5桁コードは出力に含めない。1〜3桁の数字は4桁にゼロ埋めする。

## 置き場

- 変換: `src/tradepit/core/stock_master_csv.py`（同期、ファイル I/O なし）
- CLI: `scripts/generate_stock_master.py`
- 既定の出力先: `content/stock_master.json`（`--out` で変更可）

## 非目標

- JPX サイトからの自動ダウンロード
- Excel（`.xlsx` / `.xls`）の直接読み込み
- H1 が扱えない英字・5桁コードへの読み込み器拡張
- 生成結果の同梱義務（テストは小さな fixture CSV を使う）
- 新しい `TRADEPIT_*` 環境変数

## 受け入れ基準

1. スクリプトの使い方が README と本仕様にある
2. 生成 JSON が `load_stock_master()` で読める
3. 秘密情報、個人パス、ダウンロードした JPX ファイルをコミットしない

## テスト計画

- fixture CSV から5分野と ETF / REIT 行を変換できる
- 英字コードは除外する
- 必須列欠落・未知業種はエラー
- 生成ファイルを H1 読み込み器で開ける
- CLI が `--csv` / `--out` で JSON を書く

## スモーク

```bash
uv run python scripts/generate_stock_master.py \
  --csv tests/fixtures/jpx_listed_issues_sample.csv \
  --out /tmp/stock_master.json
uv run python -c "from tradepit.core.stock_master import load_stock_master; print(load_stock_master('/tmp/stock_master.json').lookup('7203'))"
```

運営者の本番 CSV は JPX から取得し、パスだけを渡す。

## 関連

- [`sector-heatmap-features.md`](sector-heatmap-features.md)（H1 / H14）
- Issue #21
- H1 銘柄マスタ読み込み
