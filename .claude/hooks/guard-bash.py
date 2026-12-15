#!/usr/bin/env python3
"""Stops an agent before a git or gh command that AGENTS.md forbids.

A seat belt against habit, not a security boundary: it reads the command text only.
Exit 2 blocks the call and shows the reason to the agent.
"""
import json
import re
import sys

GIT = r"(?:^|[;&|(\n]\s*)(?:\w+=\S+\s+)*git(?:\s+-[Cc]\s+\S+)*\s+"
GH = r"(?:^|[;&|(\n]\s*)(?:\w+=\S+\s+)*gh\s+"
RULES = [
    (GIT + r"commit\b[^;&|\n]*\s(-\w*s\w*|--signoff)(\s|$)", "only a person may add a DCO sign-off"),
    (GIT + r"rebase\b[^;&|\n]*--signoff", "only a person may add a DCO sign-off"),
    (GIT + r"(commit|merge)\b(?s:.*)(co-authored-by:.*(claude|anthropic)|generated with)", "no AI attribution"),
    (GIT + r"(commit|push|merge|rebase)\b[^;&|\n]*\s--no-verify", "the hooks are part of the done gate"),
    (GIT + r"commit\b[^;&|\n]*\s-n(\s|$)", "the hooks are part of the done gate"),
    (GIT + r"config\b[^;&|\n]*core\.hookspath\s+(?!\.githooks)\S", "the hooks are part of the done gate"),
    (GIT + r"push\b[^;&|\n]*\s(-\w*f\w*|--force\S*|\+\S+)(\s|$)", "no force push; ask the user"),
    (GIT + r"push\b[^;&|\n]*[\s:]main(\s|$)", "main takes pull requests only"),
    (GIT + r"stash\b(?!\s+(list|show)\b)", "the stash is shared between worktrees; make a WIP commit"),
    (GH + r"pr\s+create\b(?![^;&|]*--draft)", "open every pull request as a draft"),
    (GH + r"pr\s+(merge|ready)\b", "a person decides when a pull request is ready and merged"),
    (GH + r"(?s:.*)\[x\] Protected change reviewed by a human", "only a person may tick that box"),
    (GH + r"(pr|issue)\b(?s:.*)generated with", "no AI attribution"),
]


HEREDOC = re.compile(r"(<<-?\s*(['\"]?)(\w+)\2[^\n]*\n)(?s:.*?)^\t*\3\s*$", re.MULTILINE)


def main() -> int:
    command = json.load(sys.stdin).get("tool_input", {}).get("command", "")
    # Text written to a file may mention a forbidden command. Text handed to a shell, git or gh counts.
    feeds_command = re.compile(r"(^|[;&|(]\s*|\s)(git|gh|bash|sh|zsh|eval|xargs)\s[^\n]*$")
    judged = HEREDOC.sub(
        lambda m: m.group(0) if feeds_command.search(command[command.rfind("\n", 0, m.start()) + 1 : m.end(1)].strip())
        else m.group(1),
        command,
    )
    for pattern, reason in RULES:
        if re.search(pattern, judged, re.IGNORECASE):
            print(f"Blocked by .claude/hooks/guard-bash.py: {reason} (AGENTS.md).", file=sys.stderr)
            return 2
    return 0


sys.exit(main())
