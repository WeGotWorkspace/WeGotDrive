# Agent instructions (Files client)

A native Files client in Swift on Apple's File Provider framework. It holds people's files, so the rules about data come first.

## Data rules, above everything else

1. **No local bytes are lost.** A byte the user wrote is released only after the server acknowledged exactly those bytes, or after the user discarded it. This holds for conflicts, errors, sign-out, restarts and domain removal.
2. **Never overwrite or delete silently.** Every write names the version it started from. A mismatch is a conflict, and a conflict keeps both sides.
3. **A failing test comes first** for any change to conflict rules, reconcile or sign-out policy. Commit the test before the fix.
4. Not sure whether a change can lose data? Stop and ask.

The model behind these rules is in [swift-client](.agents/skills/swift-client/SKILL.md). The proofs are in [.agents/invariants.json](.agents/invariants.json).

## Non-negotiables

- **Git:** no commit and no pull request unless the user asks. Every pull request is a draft. Never push to `main`, never force push.
- **Sign-off:** a commit needs a DCO sign-off by a person. An agent never adds one.
- **No AI attribution** in commits or pull requests: no `Co-Authored-By`, no "Generated with".
- **No `git stash`.** Worktrees share one stash list. Make a temporary `WIP` commit instead.
- **Verify before handoff:** run `scripts/done-gate.sh` and report what it printed, also what is not proven and what waits for a person.
- **English** in specs, docs, issues, pull requests and commits, whatever language the user writes: [english-only.md](.agents/skills/developer/english-only.md).
- **No live host or URL** of a real workspace in GitHub text, tests, docs or logs. Write "a hosted instance" or use `example.org`.
- **No time estimates.** Sizes only: small, medium, large.
- **No analytics or crash-reporting SDKs.**
- **Human review** for every change to `.entitlements`, `Info.plist`, the Keychain access group or signing. An agent never ticks the confirmation box in a pull request. See [human-gates.md](docs/human-gates.md).
- **No code from the web repository**, unless WeGotWorkspace B.V. holds all the copyright in it (spec, "Licence").
- **New dependency:** read its licence first and record it in `scripts/checks/dependency-licenses.json`. MIT, Apache-2.0, BSD and ISC are fine. Third-party GPL or AGPL needs a decision by the maintainer, and so does anything else.
- **Do not weaken a guardrail to get green.** A check that is wrong gets its own change, with the reason.

## Start here

Once per clone: `scripts/setup.sh` (git hooks). Then load [developer](.agents/skills/developer/SKILL.md).

## Spec first

Specs live in `.agents/specs/<issue>-<slug>/` as `spec.md`, `plan.md` and `tasks.md`. Read [000-native-files-client](.agents/specs/000-native-files-client/spec.md) before any product code.

| Work | Spec |
|------|------|
| A chunk from `plan.md` | It exists; follow its "Done when" |
| A new feature, or a change to the sync model | Required, with [plan-feature](.agents/skills/plan-feature/SKILL.md) |
| A fix, chore, docs or test change | Optional |

The sync model and decisions D1 to D9 change only when the user decides so.

## Skills index

| Skill | When to use |
|-------|-------------|
| [developer](.agents/skills/developer/SKILL.md) | Starting work, choosing a skill, several agents at once, handoff |
| [swift-client](.agents/skills/swift-client/SKILL.md) | Anything that reads, writes, syncs or resolves conflicts |
| [file-provider](.agents/skills/file-provider/SKILL.md) | The extension, domains, policies, eviction, Finder behaviour |
| [testing](.agents/skills/testing/SKILL.md) | Writing tests, invariants, the done gate |
| [security](.agents/skills/security/SKILL.md) | Tokens, Keychain, sign-in, entitlements, server input, logging |
| [clean-code](.agents/skills/clean-code/SKILL.md) | Writing or refactoring Swift |
| [plan-feature](.agents/skills/plan-feature/SKILL.md) | Designing a feature, splitting it into chunks |
| [git-workflow](.agents/skills/git-workflow/SKILL.md) | Branches, commits, pull requests |
| [code-review](.agents/skills/code-review/SKILL.md) | Reviewing a diff, before handoff |
| [verify-issue](.agents/skills/verify-issue/SKILL.md) | Checking work against an issue or a chunk |
| [document](.agents/skills/document/SKILL.md) | README, docs, recording findings |

Skills from outside this repository are not installed without the user's decision: [third-party-skills.md](docs/third-party-skills.md).
