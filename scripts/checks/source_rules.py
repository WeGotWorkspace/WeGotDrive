#!/usr/bin/env python3
"""Rules on Swift source that the compiler does not have.

- An escape hatch from strict concurrency needs a `// SAFETY: why` comment.
- A call that can remove or overwrite a file needs a `// DATA-SAFETY: why` comment
  that says why no unsent bytes can be lost.
- `onExists: replace` is never used (spec, "Operations").
The comment stands on the same line or directly above. It is for the reviewer.
"""
from __future__ import annotations

import re

import common

NEEDS_COMMENT = [
    (re.compile(r"@unchecked\s+Sendable|nonisolated\(unsafe\)|@preconcurrency|unsafeBitCast|assumeIsolated"), "SAFETY"),
    (
        re.compile(
            r"\bremoveItem\s*\(|\btrashItem\s*\(|\breplaceItem(At)?\s*\(|\bmoveItem\s*\(|\bremoveDomain\s*\("
            r"|\bremoveAllDomains\s*\(|\bevictItem\s*\(|\bunlink\s*\(|\brmdir\s*\(|\btruncate\s*\(|mode:\s*\.removeAll"
        ),
        "DATA-SAFETY",
    ),
]
NEVER = [
    (re.compile(r"onExists\W.{0,20}replace", re.I), "onExists: replace destroys the target node and its shares"),
    (re.compile(r"\bprint\s*\(|\bNSLog\s*\("), "use Logger, with private data marked private"),
]


def main() -> None:
    problems = []
    sources = [f for f in common.files() if f.endswith(".swift") and f.startswith(("Sources/", "App/"))]
    for path in sources:
        lines = common.read(path).splitlines()
        for index, line in enumerate(lines):
            code = line.split("//", 1)[0]
            above = index - 1
            while above >= 0 and lines[above].strip().startswith("//"):
                above -= 1
            comment = "\n".join(lines[above + 1 : index]) + "\n" + line[len(code) :]
            for pattern, tag in NEEDS_COMMENT:
                hit = pattern.search(code)
                if hit and not re.search(rf"// {tag}: \S+", comment):
                    problems.append(f"{path}:{index + 1}: '{hit.group(0).strip()}' needs a '// {tag}: why' comment")
            for pattern, why in NEVER:
                if pattern.search(code):
                    problems.append(f"{path}:{index + 1}: {why}")
    common.finish("source-rules", problems, f"{len(sources)} file(s)")


main()
