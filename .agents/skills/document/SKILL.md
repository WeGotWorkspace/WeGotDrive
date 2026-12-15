---
name: document
description: Writing and updating docs, README and recorded findings for the Files client. Use when behaviour, setup or knowledge changes.
---

# Document

Write a doc only when the user asked, when the chunk asks for it, or when an existing one became untrue. Fix the untrue one in the same change.

| What | Where |
|------|-------|
| Setup and status, for a newcomer | `README.md` |
| Design and decisions | `spec.md`, rejected options in `plan.md` |
| What you saw in Apple's framework | `research/` of the spec, then the rule in [file-provider](../file-provider/SKILL.md) |
| A rule agents must follow | The skill. Put it in `AGENTS.md` only when it holds for every task. |
| What a person has to do | `docs/` |
| Licences of dependencies | `THIRD_PARTY_NOTICES.md` and `scripts/checks/dependency-licenses.json` |

- One fact, one place. Link to it elsewhere.
- A finding says: what you did, what you saw, on which macOS version, and what you did not try.
- A rule that a check can enforce becomes a check. The text then says why.
- Skills stay short. `SKILL.md` has at most 150 lines, and adding a rule is a reason to remove one.
- Present tense. No history ("previously"), no promises, no dates for later.
- English, plain: [plain-language.md](../developer/plain-language.md). `python3 scripts/checks/docs.py` checks links and language.
