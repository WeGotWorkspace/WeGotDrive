"""Shared helpers for the checks in this folder. Standard library only, Python 3.9+.

Exit codes: 0 passed, 1 failed, 3 waiting for a human (not a failure, never silent).
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

PASS, FAIL, HUMAN = 0, 1, 3


def root() -> Path:
    """Repository root. GATE_ROOT lets the self-tests point a check at a fixture."""
    if os.environ.get("GATE_ROOT"):
        return Path(os.environ["GATE_ROOT"]).resolve()
    return Path(__file__).resolve().parents[2]


def git(*args: str, check: bool = True) -> str:
    result = subprocess.run(
        ["git", "-C", str(root()), *args], capture_output=True, text=True, errors="replace"
    )
    if check and result.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout if result.returncode == 0 else ""


def files() -> list[str]:
    """Tracked and new files, without ignored ones, as paths relative to the root."""
    out = git("ls-files", "-z", "--cached", "--others", "--exclude-standard")
    return sorted({f for f in out.split("\0") if f and (root() / f).is_file()})


def read(path: str) -> str:
    return (root() / path).read_text(encoding="utf-8", errors="replace")


def base_commit() -> str:
    """Where this branch left main. GATE_BASE overrides it (CI passes the PR base)."""
    explicit = os.environ.get("GATE_BASE", "")
    if explicit:
        merge_base = git("merge-base", explicit, "HEAD", check=False).strip()
        if not merge_base:
            sys.exit(f"GATE_BASE {explicit} has no common history with HEAD (shallow clone?)")
        return merge_base
    for ref in ("origin/main", "main"):
        merge_base = git("merge-base", ref, "HEAD", check=False).strip()
        if merge_base:
            return merge_base
    sys.exit("no base commit found: fetch origin/main or set GATE_BASE")


def finish(name: str, problems: list[str], ok: str, code: int = FAIL) -> None:
    if problems:
        print(f"{name}: {len(problems)} problem(s)" if code == FAIL else f"{name}: waiting for a human")
        for problem in problems:
            print(f"  - {problem}")
        sys.exit(code)
    print(f"{name}: {ok}")
    sys.exit(PASS)
