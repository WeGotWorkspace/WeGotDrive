#!/usr/bin/env python3
"""Swift 6 language mode and warnings as errors, for the package and for an Xcode project."""
from __future__ import annotations

import json
import re
import subprocess

import common


def package_problems() -> list[str]:
    dump = subprocess.run(
        ["swift", "package", "--package-path", str(common.root()), "dump-package"], capture_output=True, text=True
    )
    if dump.returncode != 0:
        return [f"swift package dump-package failed: {dump.stderr.strip()[-400:]}"]
    package = json.loads(dump.stdout)
    problems = []
    if package.get("swiftLanguageVersions") != ["6"]:
        problems.append(f"Package.swift: swiftLanguageModes is {package.get('swiftLanguageVersions')}, must be [.v6]")
    for target in package["targets"]:
        kinds = [s["kind"] for s in target.get("settings", [])]
        if target["type"] in {"binary", "system"}:
            problems.append(f"Package.swift: target {target['name']} is a {target['type']} target; not allowed")
            continue
        if not any(k.get("treatAllWarnings", {}).get("_0") == "error" for k in kinds):
            problems.append(f"Package.swift: target {target['name']} does not treat warnings as errors")
        for kind in kinds:
            if set(kind) & {"unsafeFlags", "treatWarning", "swiftLanguageMode"}:
                problems.append(f"Package.swift: target {target['name']} weakens the compiler: {kind}")
    return problems


def xcode_problems() -> list[str]:
    problems = []
    for path in common.files():
        if not path.endswith((".pbxproj", ".xcconfig")):
            continue
        text = common.read(path)
        for version in re.findall(r"\bSWIFT_VERSION\s*=\s*([\d.]+)", text):
            if not version.startswith("6"):
                problems.append(f"{path}: SWIFT_VERSION is {version}, must be 6.0 or later")
        for level in re.findall(r"\bSWIFT_STRICT_CONCURRENCY\s*=\s*\"?(\w+)", text):
            if level != "complete":
                problems.append(f"{path}: SWIFT_STRICT_CONCURRENCY is {level}, must be complete")
        values = re.findall(r"\bSWIFT_TREAT_WARNINGS_AS_ERRORS\s*=\s*\"?(\w+)", text)
        if "NO" in values or (path.endswith(".pbxproj") and not values):
            problems.append(f"{path}: SWIFT_TREAT_WARNINGS_AS_ERRORS must be YES")
    return problems


common.finish("swift-settings", package_problems() + xcode_problems(), "Swift 6 mode, warnings are errors")
