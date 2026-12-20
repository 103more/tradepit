# Specifications

Design notes and interface drafts for TradePit live here.

These documents describe intended behavior. Runtime contracts that services must
honor belong in [`schemas/`](../../schemas/).

## Index

| Spec | Status | Summary |
|---|---|---|
| [architecture-overview.md](architecture-overview.md) | draft | Service boundaries and message flow |
| [licensing-and-feature-gates.md](licensing-and-feature-gates.md) | accepted / implemented | Monthly Discord ② key; trade-share gate |
| [sector-heatmap-features.md](sector-heatmap-features.md) | backlog | 5分野ヒートマップの機能一覧（メイン配信） |
| [settlement-session.md](settlement-session.md) | implemented | 決済セッションの暦日境界、日付切替、配信開始時はクリアしない |
| [settlement-limits.md](settlement-limits.md) | implemented | 決済投稿の損益上下限とユーザー単位クールダウン（`TRADEPIT_*`） |
| [stock-master-generation.md](stock-master-generation.md) | implemented | JPX CSV から `stock_master.json` を生成（H14） |
| [own-pnl-only-mode.md](own-pnl-only-mode.md) | implemented | 制限モードで共有ヒートマップを止め、本人の自己収支だけ表示（H15） |
| [rakuten-realized-pnl-csv.md](rakuten-realized-pnl-csv.md) | implemented | 楽天実現損益 CSV の HTTP 一括読み込み（Issue #44） |
| [obs-heatmap-overlay.md](obs-heatmap-overlay.md) | implemented | OBS ヒートマップ静的 UI とスナップショットポーリング |
| [feature-template.md](feature-template.md) | template | Checklist for every new feature |
| [http-errors.md](http-errors.md) | accepted | Standard API error JSON |
| [logging.md](logging.md) | accepted | `TRADEPIT_LOG_LEVEL` + logger names |
| [obs-command-queue.md](obs-command-queue.md) | accepted | Poll + ack semantics |
| [discord-chat.md](discord-chat.md) | implemented | License fetch + `!trade` → `obs.command` |
| [youtube-chat.md](youtube-chat.md) | deferred | Default = わんコメ; adapter optional later |
| [github-repo-settings.md](github-repo-settings.md) | checklist | Description / topics / branch protection / labels / milestones |

## Conventions

- Prefer public JSON schemas over ad-hoc payloads
- Keep vendor-specific details inside `src/tradepit/integrations/`
- Document every new `TRADEPIT_*` variable in `.env.example` and `README.md`
- Start each feature from [feature-template.md](feature-template.md)
- Product access control: [licensing-and-feature-gates.md](licensing-and-feature-gates.md)
