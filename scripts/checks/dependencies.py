#!/usr/bin/env python3
"""Licence check on Swift packages, and the ban on analytics and crash-reporting SDKs.

Every pin in every Package.resolved needs a record in dependency-licenses.json with
the same version or revision, so an upgrade asks for a new look at the licence.
When the package is checked out, its LICENSE file is compared with the record.
"""
from __future__ import annotations

import json
import re

import common

RECORDS = "scripts/checks/dependency-licenses.json"
ALLOWED = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC"}
FORBIDDEN_SDKS = re.compile(
    r"firebase|crashlytics|google-?analytics|googleappmeasurement|sentry|bugsnag|app-?center|mixpanel"
    r"|amplitude|segmentio|analytics-swift|posthog|datadog|dd-sdk|newrelic|new-relic|instabug|luciq|countly"
    r"|flurry|appsflyer|adjust/ios_sdk|adjustsdk|telemetrydeck|telemetryclient|aptabase|raygun|rollbar"
    r"|kscrash|plcrashreporter|matomo|piwik|embrace-io|embraceio|smartlook|fullstory|uxcam|heap-swift"
    r"|facebook-ios-sdk|fbsdk|branchmetrics|onesignal|localytics|clevertap|braze|statsig|launchdarkly",
    re.IGNORECASE,
)
COPYLEFT = re.compile(r"GNU (AFFERO |LESSER |LIBRARY )?GENERAL PUBLIC LICENSE", re.IGNORECASE)


def pins() -> list[dict]:
    found = []
    for path in common.files():
        if path.rsplit("/", 1)[-1] != "Package.resolved":
            continue
        data = json.loads(common.read(path))
        entries = data.get("pins") or data.get("object", {}).get("pins", [])
        for pin in entries:
            url = pin.get("location") or pin.get("repositoryURL", "")
            name = pin.get("identity") or url.rsplit("/", 1)[-1].replace(".git", "").lower()
            state = pin.get("state", {})
            found.append(
                {"file": path, "name": name, "url": url, "at": state.get("version") or state.get("revision")}
            )
    return found


def licence_problems(pin: dict, record: dict | None) -> list[str]:
    where = f"{pin['name']} {pin['at']} ({pin['file']})"
    if record is None:
        return [f"{where}: no licence record in {RECORDS}"]
    problems = []
    if record.get("at") != pin["at"]:
        problems.append(f"{where}: licence was read at {record.get('at')}, read it again for this version")
    if record.get("url") != pin["url"]:
        problems.append(f"{where}: record is for {record.get('url')}, the pin is {pin['url']}")
    licence = record.get("licence", "")
    if licence not in ALLOWED and not record.get("decision"):
        problems.append(f"{where}: licence '{licence}' needs a recorded decision by the maintainer")
    checkout = common.root() / ".build" / "checkouts" / pin["url"].rsplit("/", 1)[-1].replace(".git", "")
    texts = [p for p in checkout.glob("*") if re.match(r"(licen[sc]e|copying)", p.name, re.I)]
    if checkout.is_dir() and not texts:
        problems.append(f"{where}: the package has no licence file")
    for text in texts:
        if text.is_file() and COPYLEFT.search(text.read_text(errors="replace")) and licence in ALLOWED:
            problems.append(f"{where}: recorded as {licence}, but {text.name} is a GNU licence")
    return problems


def sdk_problems() -> list[str]:
    problems = []
    for path in common.files():
        name = path.rsplit("/", 1)[-1]
        manifest = name in {"Package.swift", "Package.resolved", "project.pbxproj", "project.yml", "Podfile", "Cartfile"}
        for number, line in enumerate(common.read(path).splitlines(), 1) if manifest or name.endswith(".swift") else []:
            if not manifest and not re.match(r"\s*(@\w+\s+)*(public |internal |private )?import ", line):
                continue
            hit = FORBIDDEN_SDKS.search(line)
            if hit:
                problems.append(f"{path}:{number}: analytics or crash SDK '{hit.group(0)}' is not allowed")
    return problems


def main() -> None:
    records = {r["name"]: r for r in json.loads(common.read(RECORDS))["packages"]}
    found = pins()
    problems = sdk_problems()
    for pin in found:
        problems += licence_problems(pin, records.get(pin["name"]))
    manifest = common.read("Package.swift") if (common.root() / "Package.swift").is_file() else ""
    if re.search(r"\.package\(\s*(name:[^,]+,\s*)?(url|id):", manifest) and not any(
        p["file"] == "Package.resolved" for p in found
    ):
        problems.append("Package.swift has dependencies but Package.resolved is not committed")
    names = {p["name"] for p in found}
    problems += [f"{RECORDS}: '{n}' is not a dependency any more, remove it" for n in records if n not in names]
    for path in common.files():
        if re.search(r"\.(xcframework|framework|a|dylib)(/|$)", path):
            problems.append(f"{path}: binary dependency, its licence cannot be checked")
    common.finish("dependencies", problems, f"{len(found)} package(s), licences recorded, no banned SDK")


main()
