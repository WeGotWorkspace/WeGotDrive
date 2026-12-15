#!/usr/bin/env python3
"""Holds .agents/invariants.json against plan.md, the test sources and a real test run.

`swift test --filter Name` exits 0 when nothing matches, so a command alone proves nothing.
This check reads the xunit report of a full run and asks for tests that really ran.

invariants.py                      manifest and sources only
invariants.py --report <xml>       also the results of the run
"""
from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import common

MANIFEST = ".agents/invariants.json"
STATUSES = {"required", "pending", "external"}
PLACEHOLDER = re.compile(
    r"#expect\(\s*(Bool\()?\s*true\b|#require\(\s*true\b|\.disabled\b|\.enabled\(\s*if:\s*false|withKnownIssue"
    r"|XCTSkip|XCTAssertTrue\(\s*true\b|\bTODO\b|\bFIXME\b"
)


def plan_problems(invariants: list[dict]) -> list[str]:
    known = {i["test"] for i in invariants if i.get("test")}
    statements = " ".join(i["statement"] for i in invariants)
    problems = []
    for path in common.files():
        if not re.fullmatch(r"\.agents/specs/(?!_template)[^/]+/plan\.md", path):
            continue
        section = re.search(r"^## Invariants\n(.*?)(?=^## |\Z)", common.read(path), re.M | re.S)
        for line in section.group(1).splitlines() if section else []:
            if not line.startswith("- "):
                continue
            named = re.findall(r"--filter '?([\w|]+)", line)
            statement = re.split(r"[:,.]", line[2:], maxsplit=1)[0].strip()
            if named:
                missing = [n for group in named for n in group.split("|") if n not in known]
                problems += [f"{path}: proof '{n}' has no row in {MANIFEST}" for n in missing]
            elif statement not in statements:
                problems.append(f"{path}: invariant '{statement}' has no row in {MANIFEST}")
    return problems


def main() -> None:
    invariants = json.loads(common.read(MANIFEST))["invariants"]
    problems = plan_problems(invariants)
    sources = {f: common.read(f) for f in common.files() if f.startswith("Tests/") and f.endswith(".swift")}
    for path, text in sources.items():
        for number, line in enumerate(text.splitlines(), 1):
            hit = PLACEHOLDER.search(line)
            if hit:
                problems.append(f"{path}:{number}: placeholder or skipped test ('{hit.group(0)}')")

    ran: dict[str, list[ET.Element]] | None = None
    if "--report" in sys.argv:
        report = Path(sys.argv[sys.argv.index("--report") + 1])
        if not report.is_file():
            common.finish("invariants", [f"no test report at {report}: the tests did not run"], "")
        ran = {}
        for case in ET.parse(report).getroot().iter("testcase"):
            for part in re.split(r"[./]", case.get("classname", "")):
                ran.setdefault(part, []).append(case)

    seen = set()
    for item in invariants:
        name, status, test = item["id"], item["status"], item.get("test")
        if name in seen or status not in STATUSES or not item.get("chunk"):
            problems.append(f"{name}: duplicate id, unknown status '{status}' or no chunk")
        seen.add(name)
        if status == "external" or item.get("proof") == "gate":
            continue
        if not test:
            problems.append(f"{name}: no test name")
            continue
        homes = [p for p, text in sources.items() if re.search(rf"\b(struct|class|actor|enum)\s+{test}\b", text)]
        if status == "pending" and homes:
            problems.append(f"{name}: {test} exists in {homes[0]}, so set the status to 'required'")
        if status != "required":
            continue
        if not homes:
            problems.append(f"{name}: required, but there is no test type {test}")
            continue
        if not any(re.search(r"#expect|#require", sources[p]) for p in homes):
            problems.append(f"{name}: {homes[0]} has no #expect or #require")
        if ran is not None:
            cases = ran.get(test, [])
            if not cases:
                problems.append(f"{name}: required, but no test in {test} ran")
            if any(c.find("skipped") is not None for c in cases):
                problems.append(f"{name}: a test in {test} was skipped")
            if any(c.find("failure") is not None or c.find("error") is not None for c in cases):
                problems.append(f"{name}: a test in {test} failed")

    waiting = [i for i in invariants if i["status"] == "pending"]
    for item in waiting:
        print(f"  NOT PROVEN  {item['id']} (comes with {item['chunk']})")
    external = sum(i["status"] == "external" for i in invariants)
    proven = len(invariants) - len(waiting) - external
    how = "proven by this run" if ran is not None else "required; sources checked, not run"
    common.finish("invariants", problems, f"{proven} {how}, {len(waiting)} NOT PROVEN yet, {external} in the web repo")


main()
