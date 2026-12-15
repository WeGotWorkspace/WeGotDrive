# Several agents at once

- Split by chunk in `plan.md`. Use its "Parallel with" line. Two agents never edit the same file.
- One worktree and branch per agent: `git worktree add`. Run `scripts/setup.sh` once; the hooks setting is shared by all worktrees.
- Never `git stash`: worktrees share the list, so you can pop another agent's work. Make a `WIP` commit and rewrite it later. The pre-push hook refuses a `WIP` commit.
- Settle shared types and protocols first, in one commit, before the parallel work starts.
- One domain, one stack, one suite: mount tests and contract tests do not run in parallel on one Mac.
- A brief to another agent holds the chunk id, the files it may touch, the skills to load, and the command that proves it.
- After two or more chunks, one fresh read-only agent checks the result: [multitask-verifier.md](multitask-verifier.md).
