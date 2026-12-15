#!/usr/bin/env python3
"""Changes that a person has to look at before they land.

On a pull request (PR_BODY is set) the check fails until the description has, per category:
    - [x] Protected change reviewed by a human: <category>
Without a pull request it reports them as waiting for a human. Agents never tick the box.
The tick is a reminder, not proof: the code-owner review on main is the real gate.
"""
from __future__ import annotations

import json
import os
import re

import common

PATHS = [
    ("entitlements", re.compile(r"\.entitlements$")),
    ("info-plist", re.compile(r"Info[^/]*\.plist$|\.xcprivacy$")),
    ("signing", re.compile(r"ExportOptions[^/]*\.plist$|\.(mobileprovision|provisionprofile)$")),
    ("licence", re.compile(r"^LICENSE$|^THIRD_PARTY_NOTICES\.md$|^scripts/checks/dependency-licenses\.json$")),
    (
        "guardrails",
        re.compile(
            r"^(scripts/(checks/|done-gate\.sh|setup\.sh)|\.githooks/|\.github/|\.claude/|\.swift-format$"
            r"|AGENTS\.md$|CLAUDE\.md$|docs/human-gates\.md$)"
        ),
    ),
]
SETTINGS_FILE = re.compile(r"\.(pbxproj|xcconfig)$|(^|/)project\.yml$")
SIGNING_LINE = re.compile(
    r"CODE_SIGN|DEVELOPMENT_TEAM|PROVISIONING|ENABLE_HARDENED_RUNTIME|ENABLE_APP_SANDBOX|ENTITLEMENTS"
    r"|INFOPLIST|PRODUCT_BUNDLE_IDENTIFIER|entitlements|info:"
)
KEYCHAIN_LINE = re.compile(r"kSecAttrAccessGroup|keychain-access-groups|kSecAttrAccessible|com\.apple\.security\.")
MANIFEST = ".agents/invariants.json"


def changed_lines(base: str, path: str) -> str:
    diff = common.git("diff", "--unified=0", base, "--", path)
    if not diff and (common.root() / path).is_file():
        return common.read(path)
    return "\n".join(l[1:] for l in diff.splitlines() if l[:1] in "+-" and l[:3] not in ("+++", "---"))


def weakened_invariants(base: str) -> list[str]:
    before = common.git("show", f"{base}:{MANIFEST}", check=False)
    if not before:
        return []
    path = common.root() / MANIFEST
    now = {i["id"]: i for i in json.loads(path.read_text())["invariants"]} if path.is_file() else {}
    weaker = []
    for old in json.loads(before)["invariants"]:
        new = now.get(old["id"])
        if new is None:
            weaker.append(f"{old['id']} removed")
        elif any(new.get(k) != old.get(k) for k in ("statement", "test")):
            weaker.append(f"{old['id']} has another statement or test")
        elif old["status"] == "required" and new["status"] != "required":
            weaker.append(f"{old['id']} is no longer required")
    return weaker


def main() -> None:
    base = common.base_commit()
    names = common.git("diff", "--name-only", "--no-renames", "-z", base).split("\0")
    names += common.git("ls-files", "-z", "--others", "--exclude-standard").split("\0")
    touched: dict[str, list[str]] = {}
    for path in sorted({n for n in names if n}):
        for category, pattern in PATHS:
            if pattern.search(path):
                touched.setdefault(category, []).append(path)
        if SETTINGS_FILE.search(path) and SIGNING_LINE.search(changed_lines(base, path)):
            touched.setdefault("signing", []).append(path)
        if path.endswith((".swift", ".pbxproj", ".xcconfig", ".yml")) and KEYCHAIN_LINE.search(
            changed_lines(base, path)
        ):
            touched.setdefault("keychain", []).append(path)
    weaker = weakened_invariants(base)
    if weaker:
        touched["invariants"] = weaker
    body = os.environ.get("PR_BODY")
    ticked = set(re.findall(r"^\s*[-*] \[[xX]\] Protected change reviewed by a human: ([\w-]+)", body or "", re.M))
    open_items = [
        f"{category}: {', '.join(paths[:6])}{' and more' if len(paths) > 6 else ''}"
        for category, paths in touched.items()
        if category not in ticked
    ]
    if open_items and body is not None:
        open_items.append("a person ticks '- [x] Protected change reviewed by a human: <category>' in the description")
    common.finish(
        "protected", open_items, f"{len(touched)} protected area(s) touched, all confirmed",
        common.HUMAN if body is None else common.FAIL,
    )


main()
