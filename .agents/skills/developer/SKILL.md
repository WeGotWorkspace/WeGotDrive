---
name: developer
description: Entry point for work in the Files client: repository layout, which skill to load, and how to hand work over. Use when starting work or when unsure which skill applies.
---

# Developer

## Layout

| Path | What |
|------|------|
| `Package.swift`, `Sources/`, `Tests/` | The Swift Package. Today only `WGWCore`, with one helper so the gate has something to run. |
| `App/` | The Xcode project, from chunk `client-repo-bootstrap` on. Does not exist yet. |
| `.agents/specs/` | Specs. The main one is [000-native-files-client](../../specs/000-native-files-client/spec.md). |
| `.agents/invariants.json` | What must always hold, and the test that proves it. |
| `scripts/done-gate.sh`, `scripts/checks/` | The done gate and its checks. |

`WGWCore` and `WGWSync` use no Apple-only API: they also build on Linux. No design in them may need a long-lived process, an open connection or a whole file in memory, because of iOS.

## Which skill

| You are about to | Load |
|------------------|------|
| Touch conflicts, reconcile, the store, writes, traffic or sign-out | [swift-client](../swift-client/SKILL.md), [testing](../testing/SKILL.md) |
| Touch the extension, a domain, a policy or anything Finder shows | [file-provider](../file-provider/SKILL.md) |
| Touch tokens, the Keychain, entitlements, or parse server input | [security](../security/SKILL.md) |
| Design something new | [plan-feature](../plan-feature/SKILL.md) |
| Finish | [done-checklist.md](done-checklist.md), [code-review](../code-review/SKILL.md) |

## Working rules

1. Read the chunk in `plan.md` first. Its "Done when" is the target, its non-goals are the fence.
2. Check the open decisions in `plan.md`. If one blocks your chunk, ask.
3. Stay inside the chunk. Report other problems, do not fix them along the way.
4. What the spike saw is evidence from one Mac. Points marked V1 to V22 in the spec are unproven. Do not build on one as if it were known.
5. Something Apple's documentation does not say: try it on a real mount and write down what you saw.

More: [multitask.md](multitask.md), [english-only.md](english-only.md), [plain-language.md](plain-language.md).
