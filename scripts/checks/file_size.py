#!/usr/bin/env python3
"""A Swift source file stays at or under 800 lines. A baselined file may only shrink.

--update lowers or deletes baseline rows after a shrink. It never adds or raises one;
a new row is written by hand, with a reason, and is reviewed by the code owner.
"""
from __future__ import annotations

import sys

import common

LIMIT = 800
BASELINE = "scripts/checks/file-size-baseline.tsv"


def counted(path: str) -> bool:
    return path.endswith(".swift") and path.startswith(("Sources/", "App/"))


def load() -> dict[str, tuple[int, str]]:
    rows = {}
    for line in common.read(BASELINE).splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        path, size, reason = (line.split("\t") + ["", ""])[:3]
        rows[path] = (int(size), reason.strip())
    return rows


def main() -> None:
    sizes = {f: len(common.read(f).splitlines()) for f in common.files() if counted(f)}
    rows = load()
    if "--update" in sys.argv:
        header = [l for l in common.read(BASELINE).splitlines() if l.startswith("#")]
        kept = [
            f"{p}\t{min(size, sizes[p])}\t{reason}"
            for p, (size, reason) in sorted(rows.items())
            if sizes.get(p, 0) > LIMIT
        ]
        (common.root() / BASELINE).write_text("\n".join(header + kept) + "\n")
        rows = load()
    problems = []
    for path, size in sizes.items():
        if path not in rows:
            if size > LIMIT:
                problems.append(f"{path}: {size} lines, the limit is {LIMIT}. Split it.")
            continue
        allowed, reason = rows[path]
        if not reason:
            problems.append(f"{path}: baseline row has no reason")
        if size > allowed:
            problems.append(f"{path}: grew from {allowed} to {size} lines")
        elif size < allowed:
            problems.append(f"{path}: shrank to {size}, run file_size.py --update")
    problems += [f"{p}: baseline row for a file that is gone" for p in rows if p not in sizes]
    common.finish("file-size", problems, f"{len(sizes)} file(s), {len(rows)} on the baseline")


main()
