# CI and repository settings

Nothing on this page is switched on by the repository itself. The settings and the proposals wait for a decision by the maintainer.

## What CI runs

| Check | Runner | When |
|-------|--------|------|
| `checks`: the done gate without Swift | Linux | Every pull request, and `main` |
| `core-on-linux`: build and test the package | Linux, container `swift:6.4` | When something other than prose changed |
| `macos`: the Swift half of the done gate | GitHub-hosted `xcode-27` | Same, and only after the Linux jobs passed |
| `gate`: all of the above passed | Linux | Always; the check to require |
| `protected-changes` | Linux | Also when the description is edited |

CI cannot test Finder: a File Provider domain needs a logged-in desktop and a person who turns on the system switch.

A macOS job can wait before it starts; the first one waited five minutes. `queued` is not a failure, so do not restart it. Check the GitHub status page when it takes much longer.

Linux and macOS use the same Swift minor version, not the same patch. In the first run Linux had 6.4.3 and macOS 6.4.0. Change the container and the runner label together when the minor version changes.

## What the macOS runner costs

From GitHub's [runner prices](https://docs.github.com/en/billing/reference/actions-runner-pricing) and [included usage](https://docs.github.com/en/billing/concepts/product-billing/github-actions), read in December 2026, for a private repository:

| | Price per minute | In the $18 a month that the Team plan includes |
|---|---|---|
| macOS, standard | $0.062 | about 290 minutes |
| Linux, standard | $0.006 | about 3,000 minutes |

A macOS minute costs about ten times a Linux minute. The $18 is shared by all private repositories of the organisation. Every job is rounded up to a whole minute.

**Advice:** start with the hosted runner. The package is small, prose changes skip macOS, and a failing Linux job stops the run before the expensive part. The organisation has a spending limit on Actions that stops further usage, shared by its repositories. Look again when `provider-read-only` adds an Xcode build, or when the repository becomes public, because standard runners are free there.

**Self-hosted Mac:** not needed for what CI does now. It becomes useful for mount tests on a real domain. It must then be a separate Mac or macOS account without personal data or signing keys, and never run code from forks. GitHub announced a fee for self-hosted runners too; check the price page before choosing.

## Settings for `main`

Two rulesets, in [`.github/rulesets/`](../.github/rulesets/main-checks.json):

1. **`main-checks.json`**, no bypass: pull requests only, `gate` and `protected-changes` green on an up-to-date branch, no force push, no deletion, merge commits only. A squash would write a new commit without the sign-offs.
2. **`main-review.json`**: one approval by the code owner, given again after each push. Admins can bypass this one, inside a pull request.

**Why the bypass.** GitHub does not let you approve your own pull request. As long as agents open pull requests from the maintainer's account, the maintainer could otherwise never merge. A bot account or GitHub App for the agents fixes that: the maintainer then really approves, and the bypass can go. That is the recommended end state.

To apply them, after the workflows are on `main` and ran once:

```bash
gh api --method POST repos/WeGotWorkspace/files-client/rulesets --input .github/rulesets/main-checks.json
```

```bash
gh api --method POST repos/WeGotWorkspace/files-client/rulesets --input .github/rulesets/main-review.json
```

```bash
gh api --method PATCH repos/WeGotWorkspace/files-client -F allow_squash_merge=false -F allow_rebase_merge=false -F allow_merge_commit=true -F delete_branch_on_merge=true -F web_commit_signoff_required=true
```

```bash
gh api --method PUT repos/WeGotWorkspace/files-client/actions/permissions/workflow -f default_workflow_permissions=read -F can_approve_pull_request_reviews=false
```

GitHub has no setting that makes every pull request a draft. Here it is a rule for agents, and the Claude Code hook blocks `gh pr create` without `--draft`. A draft cannot be merged.

## Proposal: automatic review on pull requests

The web repository has a review loop: an agent reviews a ready pull request, a second one fixes what it found, and a person decides. Not built here.

**Advice:** take only the reviewer half, once the first real client code lands.

- It starts when a person adds a label, not on every push. It reads code, posts one review, and changes nothing.
- It follows the `code-review` skill, data safety first, and answers one question on every pull request: which path can release local bytes too early?
- The prompt and the workflow logic come from `main`, so a pull request cannot rewrite its own reviewer.
- It never counts as the required approval.
- Leave the automatic fixer out. A fix to a sync rule needs a failing test and a person, not a loop that works towards green.

It needs a GitHub App, a model key as a repository secret, and a budget. Those are decisions for the maintainer.
