#!/usr/bin/env python3
"""Commit messages: Conventional Commits, no AI attribution, and a DCO sign-off by a person.

`commits.py` checks the commits of this branch. A missing sign-off waits for a human,
because an agent may not certify the DCO; with --require-signoff (pre-push, CI) it fails.
`commits.py --message <file>` checks one message, for the commit-msg hook.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import common

SUBJECT = re.compile(r"^(feat|fix|docs|chore|refactor|test|ci|build|perf|revert)(\([\w./-]+\))?!?: \S")
ATTRIBUTION = re.compile(
    r"^\s*co-authored-by:.*\b(claude|anthropic|copilot|cursor|codex|openai|gemini|\w*\[bot\])"
    r"|generated (with|by) .{0,5}(claude|copilot|cursor|codex|chatgpt|gemini)|noreply@anthropic\.com",
    re.IGNORECASE | re.MULTILINE,
)
SIGNOFF = re.compile(r"^Signed-off-by: .+ <([^>]+)>\s*$", re.MULTILINE)


def message_problems(message: str) -> list[str]:
    problems = []
    if not SUBJECT.match(message):
        problems.append("the subject is not a Conventional Commit (for example 'fix(sync): keep both versions')")
    if ATTRIBUTION.search(message):
        problems.append("AI attribution is not allowed in commits")
    return problems


def check_branch() -> None:
    problems, unsigned = [], []
    log = common.git("log", "--no-merges", "--format=%H%x1f%ae%x1f%ce%x1f%B%x1e", f"{common.base_commit()}..HEAD")
    commits = [c.strip("\n") for c in log.split("\x1e") if c.strip()]
    for commit in commits:
        sha, author, committer, message = commit.split("\x1f", 3)
        label = f"{sha[:10]} {message.splitlines()[0] if message.strip() else '(empty)'}"
        problems += [f"{label}: {p}" for p in message_problems(message)]
        signers = {s.lower() for s in SIGNOFF.findall(message)}
        if not signers & {author.lower(), committer.lower()}:
            unsigned.append(f"{label}: no DCO sign-off by its author")
    if unsigned:
        unsigned.append("a person signs with: git rebase --signoff <base>. Agents never add a sign-off.")
    if problems or (unsigned and "--require-signoff" in sys.argv):
        common.finish("commits", problems + unsigned, "")
    common.finish("commits", unsigned, f"{len(commits)} commit(s), all signed off", common.HUMAN)


if "--message" in sys.argv:
    text = Path(sys.argv[sys.argv.index("--message") + 1]).read_text(encoding="utf-8")
    text = "\n".join(l for l in text.splitlines() if not l.startswith("#")).lstrip()
    skip = re.match(r"(Merge |fixup! |squash! |WIP\b)", text)
    common.finish("commit-message", [] if skip else message_problems(text), "ok")
else:
    check_branch()
