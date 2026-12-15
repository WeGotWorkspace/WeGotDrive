---
name: code-review
description: Review checklist for the Files client, data safety first. Use when reviewing a diff or before handing over your own work.
---

# Code review

Read the chunk or issue first, then the tests, then the code. Give file and line, what goes wrong and when.

## 1. Can it lose bytes?

Walk through each changed write, delete, evict and sign-out path, and ask at every step:

- What if the process is killed here?
- What if the server said yes, but we never heard it?
- What if the file or node changed during this `await`?
- What if this list is incomplete? Does something then count as deleted?
- What if a second process or domain does the same now?

Every `// DATA-SAFETY:` comment is a claim. Check it.

## 2. Is it proven?

- Does the test fail without the change? Name a wrong implementation that would still pass.
- Conflict rules, reconcile, sign-out: did the failing test come first? Look at `git log`.
- Did the chunk's invariant go to `required`?
- Is a "Done when" point without evidence called done?

## 3. Does it fit?

- The spec's rules and terms, and the chunk's non-goals.
- [security](../security/SKILL.md) when it touches tokens, parsing, entitlements or logs.
- [clean-code](../clean-code/SKILL.md).
- Assumptions about Apple's framework: is there a finding, or is it a guess?
- Did a guardrail, baseline, licence record or invariant become weaker? Say it, even when there is a good reason.

## Result

| Level | Examples |
|-------|----------|
| **Block** | A path that can lose or overwrite data, a missing or placeholder test for a data rule, a secret, a new permission without a reason, an unreviewed licence, a claim without evidence |
| **Should fix** | An unclear error, a missing edge case without data risk, Dutch in docs |
| **Nit** | Taste. At most three. |

A green gate is where review starts, not the end. Do not review only your own work on data rules: ask for a fresh reviewer ([multitask-verifier.md](../developer/multitask-verifier.md)).
