# GitHub repository settings checklist

Status: **applied** on 2026-12-13 via `gh` (account `103more`).

## About

- **Description:** `株式トレーダーの雑談配信用システム`（既存のまま維持）
- **Topics:** `python`, `docker`, `streaming`, `obs`, `youtube`, `websocket`, `gplv3`, `uv`
- **License:** GPL-3.0（`LICENSE` から検出）

## Branch protection (`main`)

Current rules:

- Require status checks (strict / up-to-date): `secret-scan`, `lint-and-test`, `docker-build`
- Force pushes: disabled
- Branch deletions: disabled
- Require PR reviews: **off**（ソロ運用向け。共同開発開始時に ON）
- Enforce for admins: **off**（緊急の直接 push を残す。厳格化するなら ON）

Re-apply example:

```bash
gh repo edit 103more/tradepit \
  --add-topic python --add-topic docker --add-topic streaming \
  --add-topic obs --add-topic youtube --add-topic websocket \
  --add-topic gplv3 --add-topic uv

gh api -X PUT repos/103more/tradepit/branches/main/protection \
  -H "Accept: application/vnd.github+json" \
  --input - <<'EOF'
{
  "required_status_checks": {
    "strict": true,
    "contexts": ["secret-scan", "lint-and-test", "docker-build"]
  },
  "enforce_admins": false,
  "required_pull_request_reviews": null,
  "restrictions": null,
  "allow_force_pushes": false,
  "allow_deletions": false
}
EOF
```

## Features

- Issues: enabled（`.github/ISSUE_TEMPLATE/`）
- Dependabot: enabled（`.github/dependabot.yml`）
- Security reports: `SECURITY.md`
