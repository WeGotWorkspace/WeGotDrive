# Plain language

| Text | Reader | Level |
|------|--------|-------|
| Goal, issue summary, text in the app | Customers and the product lead | Plain English, B1. No code, paths or protocol names. |
| The rest of an issue, specs, docs, skills | A developer new to this area | Technical English, B2. Explain an internal name the first time. |

Short sentences, one point each, common words, active voice. Say what happens to the person's files in concrete terms: "The file stays on your Mac until it is uploaded", not "dirty state is preserved".

Every issue starts with:

```markdown
## Summary

**What:** what is wrong, or what changes, in one sentence
**Who notices:** which people see the difference, and when
**If we wait:** what happens if this is not done now
```

The product lead must be able to rank the issue from these three lines. Say plainly when files can be lost.
