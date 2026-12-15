#!/usr/bin/env python3
"""Structure of the agent docs: complete specs, working links, a true skills index, English."""
from __future__ import annotations

import re

import common

DUTCH = set(
    "het een niet wordt worden geen deze dit maar voor naar bij zijn hebben heeft kunnen moet moeten ook nog wij jij"
    " omdat zodat alleen gebruiker bestand bestanden wijziging wijzigingen daarna altijd nooit waarom hoe welke".split()
)
SPEC_FILES = {
    "spec.md": ["Source: ", "## Goal", "## Non-goals"],
    "plan.md": ["## What exists", "## Invariants", "## Chunks"],
    "tasks.md": ["## Chunks"],
}


def without_code(text: str) -> str:
    text = re.sub(r"^```.*?^```", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.M | re.S)
    return re.sub(r"`[^`\n]*`", "", text)


def slug(heading: str) -> str:
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def link_problems(path: str, text: str) -> list[str]:
    problems = []
    for target in re.findall(r"\]\(([^)\s]+)\)", without_code(text)):
        if re.match(r"[a-z]+:", target):
            continue
        file_part, _, anchor = target.partition("#")
        full = (common.root() / path).parent / file_part if file_part else common.root() / path
        if not full.exists():
            problems.append(f"{path}: broken link {target}")
        elif anchor and full.suffix == ".md":
            headings = {slug(h) for h in re.findall(r"^#+ (.+)$", full.read_text(encoding="utf-8"), re.M)}
            if anchor not in headings:
                problems.append(f"{path}: no heading for {target}")
    return problems


def spec_problems() -> list[str]:
    problems = []
    specs = common.root() / ".agents" / "specs"
    for folder in sorted(p for p in specs.iterdir() if p.is_dir()):
        where = folder.relative_to(common.root())
        for name, needed in SPEC_FILES.items():
            if not (folder / name).is_file():
                problems.append(f"{where}: {name} is missing")
                continue
            text = (folder / name).read_text(encoding="utf-8")
            problems += [f"{where}/{name}: no '{n.strip()}'" for n in needed if n not in text]
        if folder.name == "_template" or any(p.startswith(str(where)) for p in problems):
            continue
        in_plan = set(re.findall(r"^- \*\*id:\*\* `([\w-]+)`", (folder / "plan.md").read_text(encoding="utf-8"), re.M))
        in_tasks = set(re.findall(r"^\| `([\w-]+)`", (folder / "tasks.md").read_text(encoding="utf-8"), re.M))
        problems += [f"{where}: chunk '{c}' is not in both plan.md and tasks.md" for c in sorted(in_plan ^ in_tasks)]
    return problems


def skill_problems() -> list[str]:
    problems = []
    index = common.read("AGENTS.md")
    for folder in sorted(p for p in (common.root() / ".agents" / "skills").iterdir() if p.is_dir()):
        skill = folder / "SKILL.md"
        text = skill.read_text(encoding="utf-8") if skill.is_file() else ""
        front = re.match(r"---\nname: (\S+)\ndescription: (.{20,})\n", text)
        if not front or front.group(1) != folder.name:
            problems.append(f".agents/skills/{folder.name}: SKILL.md needs 'name: {folder.name}' and a description")
        if len(text.splitlines()) > 150:
            problems.append(f".agents/skills/{folder.name}: SKILL.md is over 150 lines, nobody will read it")
        if f".agents/skills/{folder.name}/" not in index:
            problems.append(f"AGENTS.md: the skills index does not list {folder.name}")
    return problems


def main() -> None:
    docs = [f for f in common.files() if f.endswith(".md")]
    problems = spec_problems() + skill_problems()
    for path in docs:
        text = common.read(path)
        problems += link_problems(path, text)
        for number, line in enumerate(without_code(text).splitlines(), 1):
            words = set(re.findall(r"[a-z]+", line.lower())) & DUTCH
            if len(words) >= 3:
                problems.append(f"{path}:{number}: reads as Dutch ({', '.join(sorted(words))}); write English")
    common.finish("docs", problems, f"{len(docs)} document(s)")


main()
