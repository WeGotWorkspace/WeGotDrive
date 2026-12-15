# Done checklist

- [ ] `scripts/done-gate.sh` ran on the final state, and its last lines are in the handoff.
- [ ] The chunk's "Done when" is met, point by point, with evidence ([verify-issue](../verify-issue/SKILL.md)).
- [ ] Tests came first for conflict rules, reconcile and sign-out policy. `git log` shows it.
- [ ] An invariant this chunk delivers went from `pending` to `required` in `.agents/invariants.json`.
- [ ] Every new call that can remove or overwrite a file has a true `// DATA-SAFETY:` comment.
- [ ] Extension work: the mount test ran on a real domain, by you, before the handoff.
- [ ] Nothing in the handoff claims more than was run. "Not tested" is a fine answer, silence is not.
- [ ] What waits for a person is listed: sign-off, protected changes, UI, Finder checks ([human-gates.md](../../../docs/human-gates.md)).
- [ ] No unrelated changes, no secrets, no debug output.

If a step could not run, say which one and why.
