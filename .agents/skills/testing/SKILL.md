---
name: testing
description: How to test the Files client: failing test first, Swift Testing, model-based tests, the invariants manifest and the done gate. Use when writing tests, proving an invariant or when the gate is red.
---

# Testing

## Order

For conflict rules, reconcile and sign-out policy: write the test, see it fail for the right reason, commit it, then write the fix in the next commit. For other behaviour the same order is preferred. A bug fix always starts with a test that shows the bug.

A failing test on its own commit is fine on a branch. The gate judges the branch tip.

## Kinds of tests

1. **Pure logic**, the largest part. Table-driven with `@Test(arguments:)`, one table per rule.
2. **Model-based**: a fake server, random local and remote edits, deletes, moves, offline periods and restarts. Assert that no bytes are lost and that both sides end equal. Print the seed on failure and make it replayable.
3. **Contract tests** against a local stack with a pinned server version.
4. **Mount tests** on a real domain, from a script, with a second actor through the API.
5. **Finder checks** by a person: [human-gates.md](../../../docs/human-gates.md).

Every sync test also runs on an empty store. Also test the kill: stop after each step of an operation that has more than one, restart, and check the bytes.

## Rules

- Swift Testing (`@Suite`, `@Test`, `#expect`, `#require`). Give the type the name that the manifest uses.
- No real time, network or randomness in logic tests. Pass in a clock, a transport and a seed.
- No `sleep` to wait for a result. Wait for the condition, with a limit.
- A fake server has to refuse what the real one refuses: wrong base version, existing name, pending hash.
- Do not test source text. Do not mock the thing you test.
- No `#expect(true)`, `.disabled`, `withKnownIssue` or `TODO` in tests. The gate refuses them.

## The invariants manifest

[.agents/invariants.json](../../invariants.json) ties each invariant in `plan.md` to a test type.

| Status | Meaning | Gate |
|--------|---------|------|
| `pending` | No test yet | Prints NOT PROVEN. Fails once a type with that name exists. |
| `required` | Proven by its tests | Fails when the type is missing, nothing ran, or a test was skipped or failed. |
| `external` | Proven by the web repository | Listed only |

- The chunk that brings the test sets `required` in the same pull request.
- Going back, or changing the statement or test name, needs a person ("Protected change").
- The gate cannot judge whether a test is *good*. The reviewer asks: which wrong implementation would still pass?
- Never trust the exit code of `swift test --filter Name` alone. It is 0 when nothing matched.

## The done gate

```bash
scripts/done-gate.sh              # everything, the same as CI
scripts/done-gate.sh --no-swift   # only the checks without Swift, fast
python3 scripts/checks/docs.py    # one check
```

`FAILED` means fix it. `WAITING FOR A HUMAN` means report it. `NOT PROVEN` means do not claim it. A change to a check needs a case in `scripts/checks/tests/test_checks.py` that turns red.
