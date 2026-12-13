# GitHub repository settings checklist

Apply these settings in the GitHub UI (or `gh`) after the initial docs land.

## About

- **Description:** `Stock trader chat streaming system (GPL-3.0)`
- **Topics:** `python`, `docker`, `streaming`, `obs`, `youtube`, `websocket`, `gplv3`, `uv`
- **License:** GPL-3.0 (already detected from `LICENSE`)

## Branch protection (`main`)

Recommended rules:

1. Require a pull request before merging (optional for solo maintainers; enable when collaboration starts)
2. Require status checks to pass before merging:
   - `secret-scan`
   - `lint-and-test`
   - `docker-build`
3. Do not allow bypassing the above checks for administrators (optional but preferred)
4. Restrict force pushes and deletions

Example with GitHub CLI (requires `gh auth login`):

```bash
gh api -X PATCH repos/103more/tradepit \
  -f description='Stock trader chat streaming system (GPL-3.0)' \
  -f homepage=''

gh api -X PUT repos/103more/tradepit/topics \
  -H 'Accept: application/vnd.github+json' \
  -f names[]=python -f names[]=docker -f names[]=streaming \
  -f names[]=obs -f names[]=youtube -f names[]=websocket \
  -f names[]=gplv3 -f names[]=uv

gh api -X PUT repos/103more/tradepit/branches/main/protection \
  -H 'Accept: application/vnd.github+json' \
  --input - <<'EOF'
{
  "required_status_checks": {
    "strict": true,
    "contexts": ["secret-scan", "lint-and-test", "docker-build"]
  },
  "enforce_admins": true,
  "required_pull_request_reviews": null,
  "restrictions": null,
  "allow_force_pushes": false,
  "allow_deletions": false
}
EOF
```

## Features

- Issues: enabled (templates under `.github/ISSUE_TEMPLATE/`)
- Discussions: optional
- Security advisories: use `SECURITY.md` reporting path
