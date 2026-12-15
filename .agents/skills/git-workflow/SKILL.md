---
name: git-workflow
description: Branches, commits, sign-off and pull requests in the Files client. Use before committing, pushing or opening a pull request.
---

# Git workflow

**Ask first.** No commit, push or pull request unless the user asked for that step.

## Branches

`feat/`, `fix/`, `chore/`, `docs/`, `refactor/` or `test/`, plus a short name, from the latest `origin/main`. `main` takes pull requests only.

## Commits

- Conventional Commits: `fix(sync): keep both versions when the base is gone`. Say why in the body.
- One logical step per commit. A test for a data rule comes in its own commit before the fix.
- No AI attribution of any kind.
- No `git stash`. Use a commit that starts with `WIP`, and rewrite it before the push.
- Never `--no-verify`.

**Sign-off.** Each commit needs a `Signed-off-by` line by its author ([DCO](https://developercertificate.org/)). It is a legal statement, so only a person makes it. An agent leaves it out and reports it. The person then runs:

```bash
git rebase --signoff origin/main
```

## Hooks

`scripts/setup.sh` turns them on.

| Hook | Does |
|------|------|
| `commit-msg` | Message form, no AI attribution |
| `pre-commit` | Secrets, format of staged Swift files |
| `pre-push` | The done gate, with sign-off required. Refuses a push to `main` and uncommitted changes. |

## Pull requests

- Always a draft: `gh pr create --draft`. The user marks it ready and merges it.
- Fill in the template. Say what was **not** tested.
- No address of a live workspace, no personal data, no log with file names.
- A change to entitlements, `Info.plist`, signing, the Keychain group, licences, invariants or the guardrails fails CI until a **person** ticks the line for it in the description. Never tick it yourself.
- UI waits for a person, with a screenshot.
- Fix a red check at its cause. Do not rerun until it is green.
