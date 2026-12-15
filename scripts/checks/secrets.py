#!/usr/bin/env python3
"""Looks for credentials in the files and in the lines this branch added, also when a
later commit removed them. Patterns only: it finds well-known shapes, not every secret.
"""
from __future__ import annotations

import re

import common

PATTERNS = {
    "private key": r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----",
    "GitHub token": r"\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{40,}",
    "AWS key": r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b",
    "Anthropic or OpenAI key": r"\bsk-[A-Za-z0-9_-]{32,}",
    "Slack token": r"\bxox[abprs]-[A-Za-z0-9-]{10,}",
    "Google key": r"\bAIza[A-Za-z0-9_-]{35}\b",
    "JSON web token": r"\beyJ[A-Za-z0-9_-]{15,}\.eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{10,}",
    "credentials in a URL": r"\bhttps?://[^\s/:@<>{}$]+:[^\s/@<>{}$]+@",
    "app-specific password": r"(?i)(?:apple|notary|app.specific).{0,30}\b[a-z]{4}-[a-z]{4}-[a-z]{4}-[a-z]{4}\b",
    "assigned secret": r"(?i)\b(?:password|passwd|secret|api_?key|access_?token|refresh_?token|client_?secret)\w*"
    r"[\"']?\s*(?::\s*String\s*)?[:=]\s*[\"'][^\"'\s$\\{<]{8,}[\"']",
}
COMPILED = {name: re.compile(p) for name, p in PATTERNS.items()}
BANNED_FILES = re.compile(r"\.(p8|p12|pfx|cer|key|pem|mobileprovision|provisionprofile)$|(^|/)\.env(\.|$)")
ALLOW = "secret-scan: allow"


def scan(line: str) -> str | None:
    if ALLOW in line:
        return None
    return next((name for name, pattern in COMPILED.items() if pattern.search(line)), None)


def main() -> None:
    problems = []
    paths = common.files()
    for path in paths:
        if BANNED_FILES.search(path):
            problems.append(f"{path}: signing material or local secrets do not belong in the repository")
        for number, line in enumerate(common.read(path).splitlines(), 1):
            hit = scan(line)
            if hit:
                problems.append(f"{path}:{number}: looks like a {hit}")
    commit = ""
    for line in common.git("log", "-p", "--format=commit %H", f"{common.base_commit()}..HEAD").splitlines():
        if line.startswith("commit "):
            commit = line[7:17]
        elif line.startswith("+") and scan(line):
            problems.append(f"commit {commit}: added what looks like a {scan(line)}; rewrite the commit and revoke it")
    common.finish("secrets", problems, f"{len(paths)} file(s) and this branch's commits look clean")


main()
