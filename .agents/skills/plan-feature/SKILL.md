---
name: plan-feature
description: Planning a feature for the Files client: research, spec, plan and tasks, split into chunks that can be proven. Use when designing a feature or changing the sync model.
---

# Plan a feature

```text
Issue (what and why) → spec.md (design) → plan.md (chunks) → tasks.md (who, where, proof)
```

Copy [specs/_template](../../specs/_template/spec.md) to `.agents/specs/<issue>-<slug>/`. Without an issue: `000-<slug>` and `Source: ad-hoc`.

## Steps

1. **Read** the main [spec](../../specs/000-native-files-client/spec.md). Its sync model and decisions hold, unless the user reopens one.
2. **Look first.** Every "What exists" line cites a file and line, or a finding. Say what you did not check.
3. **Name the risk to data.** Which path could release bytes early? Each answer becomes an invariant.
4. **Split into chunks.** Each ends in something that can be shown, and goes through the gate on its own. Pure logic comes before anything that needs Finder.
5. **Ask** for what only the user can decide. List the options with your recommendation.

## Rules

- "Done when" is a state you can check, not an activity. "Verify with" is a command or a named checklist.
- A new invariant gets a row in `.agents/invariants.json` in the same change, with status `pending`. The gate compares the two.
- Something that depends on Apple's undocumented behaviour becomes a verification point, with the chunk that will prove it.
- Rejected options go under "Considered", with the reason.
- Say for which parts a person has to look ([human-gates.md](../../../docs/human-gates.md)).
- Sizes are small, medium or large. No time estimates.
- Server changes belong to the web repository. Describe them here as a separate chunk.
- Write for the reader: [english-only.md](../developer/english-only.md), [plain-language.md](../developer/plain-language.md).
