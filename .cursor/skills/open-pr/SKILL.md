---
name: open-pr
description: Opens a focused TradePit pull request from a feature branch. Use when implementation is verified and the work should be handed back for human review, or when the user asks to create a PR.
---

# Open a TradePit pull request

Humans merge. Agents open the PR and stop.

## Checklist

- [ ] Work is on a branch from `main`, not on `main`
- [ ] Diff matches one Issue
- [ ] Verification commands passed
- [ ] `verifier` report is attached or summarized
- [ ] No secrets in the diff, PR body, or logs

## Steps

1. Confirm `git status` shows only the intended files.
2. Run:

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

3. Commit only when the user or coordinator asked for a commit.
4. Push the branch and create the PR against `main`.
5. Fill `.github/PULL_REQUEST_TEMPLATE.md`:
   - Summary
   - Linked Issue
   - Checklist
   - Test plan with commands and results
6. Return the PR URL. Do not merge. Do not push to `main`.

## PR body must include

- What changed and why
- Acceptance criteria covered
- Commands run and whether they passed
- Anything that still needs a local OBS, Discord, or visual check
