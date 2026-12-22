#!/usr/bin/env python3
"""Every check has to turn red. Each test builds a small repository and breaks one rule."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECKS = Path(__file__).resolve().parents[1]
HOOK = CHECKS.parents[1] / ".claude" / "hooks" / "guard-bash.py"
TICK = "- [x] Protected change reviewed by a human: "
# A git hook runs with GIT_DIR and friends set. Passed on, they send every git call
# below to the repository being pushed instead of the fixture.
ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
# Put together here, so that this file does not trip the secrets check itself.
FAKE_TOKEN = "ghp_" + "a1B2" * 9
PLAN = "## Invariants\n\n- Bytes: kept. Proof: `cmd: swift test --filter BytesTests`\n"


class Fixture(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.org")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "core.hooksPath", "/dev/null")
        self.write("Package.swift", "// empty\n")
        self.write("scripts/checks/file-size-baseline.tsv", "# path\tlines\treason\n")
        self.licences([])
        self.invariant("pending")
        self.write(".agents/specs/001-x/plan.md", PLAN)
        self.commit("chore: start")
        self.git("checkout", "-q", "-b", "work")

    def git(self, *args: str) -> None:
        subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True, env=ENV)

    def write(self, path: str, text: str) -> None:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)

    def commit(self, message: str) -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def licences(self, packages: list) -> None:
        self.write("scripts/checks/dependency-licenses.json", json.dumps({"packages": packages}))

    def invariant(self, status: str) -> None:
        row = {"id": "bytes", "statement": "Bytes", "test": "BytesTests", "chunk": "x", "status": status}
        self.write(".agents/invariants.json", json.dumps({"invariants": [row]}))

    def run_check(self, name: str, *args: str, **env: str) -> tuple[int, str]:
        clean = {k: v for k, v in ENV.items() if k not in ("PR_BODY", "GATE_BASE")}
        result = subprocess.run(
            [sys.executable, str(CHECKS / f"{name}.py"), *args],
            capture_output=True, text=True, env={**clean, "GATE_ROOT": str(self.root), **env},
        )
        return result.returncode, result.stdout + result.stderr

    def expect(self, code: int, text: str, name: str, *args: str, **env: str) -> None:
        got, output = self.run_check(name, *args, **env)
        self.assertEqual(got, code, output)
        self.assertIn(text, output)


class FileSize(Fixture):
    def test_limit_and_ratchet(self) -> None:
        self.write("Sources/A.swift", "x\n" * 800)
        self.expect(0, "1 file(s)", "file_size")
        self.write("Sources/A.swift", "x\n" * 801)
        self.expect(1, "the limit is 800", "file_size")
        self.write("scripts/checks/file-size-baseline.tsv", "Sources/A.swift\t801\tapproved\n")
        self.expect(0, "1 on the baseline", "file_size")
        self.write("Sources/A.swift", "x\n" * 802)
        self.expect(1, "grew from 801", "file_size")
        self.write("scripts/checks/file-size-baseline.tsv", "Sources/A.swift\t900\tapproved\n")
        self.expect(1, "shrank to 802", "file_size")
        self.expect(0, "1 on the baseline", "file_size", "--update")


class Dependencies(Fixture):
    URL = "https://example.org/acme/kit.git"

    def pin(self, url: str = URL, version: str = "1.0.0") -> None:
        pin = {"identity": "kit", "location": url, "state": {"version": version, "revision": "abc"}}
        self.write("Package.resolved", json.dumps({"pins": [pin], "version": 3}))

    def record(self, **extra: str) -> None:
        self.licences([{"name": "kit", "url": self.URL, "at": "1.0.0", "licence": "MIT", **extra}])

    def test_licences(self) -> None:
        self.pin()
        self.expect(1, "no licence record", "dependencies")
        self.record()
        self.expect(0, "1 package(s)", "dependencies")
        self.pin(version="1.1.0")
        self.expect(1, "read it again", "dependencies")
        self.pin()
        self.record(licence="GPL-3.0-only")
        self.expect(1, "needs a recorded decision", "dependencies")
        self.record(licence="MPL-2.0", decision="2026-12-15, maintainer")
        self.expect(0, "1 package(s)", "dependencies")

    def test_record_is_compared_with_the_licence_file(self) -> None:
        self.pin()
        self.record()
        self.write(".gitignore", ".build/\n")
        self.write(".build/checkouts/kit/LICENSE", "GNU GENERAL PUBLIC LICENSE\nVersion 3\n")
        self.expect(1, "is a GNU licence", "dependencies")

    def test_analytics_and_crash_sdks(self) -> None:
        self.write("App/Files.xcodeproj/project.pbxproj", 'repositoryURL = "https://github.com/getsentry/sentry-cocoa";\n')
        self.expect(1, "'sentry' is not allowed", "dependencies")

    def test_import_of_a_banned_sdk(self) -> None:
        self.write("Sources/A.swift", "import FirebaseCore\n")
        self.expect(1, "is not allowed", "dependencies")

    def test_unresolved_dependency(self) -> None:
        self.write("Package.swift", f'.package(url: "{self.URL}", from: "1.0.0")\n')
        self.expect(1, "Package.resolved is not committed", "dependencies")


class Secrets(Fixture):
    def test_file_history_and_key_files(self) -> None:
        self.expect(0, "look clean", "secrets")
        self.write("notes.txt", f"token {FAKE_TOKEN}\n")
        self.expect(1, "notes.txt:1: looks like a GitHub token", "secrets")
        self.commit("chore: oops")
        self.write("notes.txt", "gone\n")
        self.commit("chore: hide it")
        self.expect(1, "added what looks like", "secrets")

    def test_key_file(self) -> None:
        self.write("AuthKey.p8", "x")
        self.expect(1, "signing material", "secrets")


class SourceRules(Fixture):
    def test_comments_are_required(self) -> None:
        self.write("Sources/A.swift", "try manager.removeItem(at: url)\n")
        self.expect(1, "DATA-SAFETY", "source_rules")
        self.write("Sources/A.swift", "// DATA-SAFETY: a temp file we made\ntry manager.removeItem(at: url)\n")
        self.expect(0, "1 file(s)", "source_rules")
        self.write("Sources/A.swift", "final class A: @unchecked Sendable {}\n")
        self.expect(1, "SAFETY", "source_rules")
        self.write("Sources/A.swift", '// DATA-SAFETY: fine\nlet a = ["onExists": "replace"]\n')
        self.expect(1, "destroys the target node", "source_rules")


class Commits(Fixture):
    def test_rules(self) -> None:
        self.write("a", "1")
        self.commit("feat: a")
        self.expect(3, "no DCO sign-off", "commits")
        self.expect(1, "no DCO sign-off", "commits", "--require-signoff")
        self.git("commit", "-q", "--amend", "-m", "feat: a\n\nSigned-off-by: Test <test@example.org>")
        self.expect(0, "all signed off", "commits", "--require-signoff")
        self.git("commit", "-q", "--amend", "-m", "feat: a\n\nSigned-off-by: Other <other@example.org>")
        self.expect(1, "no DCO sign-off", "commits", "--require-signoff")
        self.git("commit", "-q", "--amend", "-m", "feat: a\n\nCo-Authored-By: Claude <noreply@anthropic.com>")
        self.expect(1, "AI attribution", "commits")
        self.git("commit", "-q", "--amend", "-m", "did things")
        self.expect(1, "Conventional Commit", "commits")


class Protected(Fixture):
    def test_needs_a_tick_per_category(self) -> None:
        self.write("App/Mac/Files.entitlements", "<plist/>")
        self.write("App/Mac/Info.plist", "<plist/>")
        self.expect(3, "entitlements", "protected")
        self.expect(1, "info-plist", "protected", PR_BODY="")
        self.expect(1, "info-plist", "protected", PR_BODY=TICK + "entitlements")
        self.expect(0, "all confirmed", "protected", PR_BODY=f"{TICK}entitlements\n{TICK}info-plist\n")

    def test_signing_lines_only(self) -> None:
        self.write("App/F.xcodeproj/project.pbxproj", "objectVersion = 77;\n")
        self.expect(0, "0 protected", "protected", PR_BODY="")
        self.write("App/F.xcodeproj/project.pbxproj", "DEVELOPMENT_TEAM = X;\n")
        self.expect(1, "signing", "protected", PR_BODY="")

    def test_weaker_invariant(self) -> None:
        self.invariant("required")
        self.commit("test: require it")
        base = {"GATE_BASE": "HEAD", "PR_BODY": ""}
        self.expect(0, "0 protected", "protected", **base)
        self.invariant("pending")
        self.expect(1, "no longer required", "protected", **base)


class Invariants(Fixture):
    SUITE = "import Testing\nstruct BytesTests {\n  @Test func kept() { #expect(value == 2) }\n}\n"

    def report(self, cases: str) -> str:
        self.write("report.xml", f"<testsuites><testsuite>{cases}</testsuite></testsuites>")
        return str(self.root / "report.xml")

    def test_pending_is_reported_and_never_called_proven(self) -> None:
        self.expect(0, "NOT PROVEN  bytes", "invariants")

    def test_pending_with_a_test_has_to_become_required(self) -> None:
        self.write("Tests/T.swift", self.SUITE)
        self.expect(1, "set the status to 'required'", "invariants")

    def test_required(self) -> None:
        self.invariant("required")
        self.expect(1, "there is no test type BytesTests", "invariants")
        self.write("Tests/T.swift", self.SUITE)
        self.expect(1, "the tests did not run", "invariants", "--report", str(self.root / "none.xml"))
        self.expect(1, "no test in BytesTests ran", "invariants", "--report", self.report(""))
        case = '<testcase classname="M.BytesTests" name="kept()">{}</testcase>'
        self.expect(1, "was skipped", "invariants", "--report", self.report(case.format("<skipped/>")))
        self.expect(1, "failed", "invariants", "--report", self.report(case.format("<failure/>")))
        self.expect(0, "1 proven by this run", "invariants", "--report", self.report(case.format("")))

    def test_placeholders(self) -> None:
        self.invariant("required")
        for body in ("#expect(true)", "#expect(Bool(true))", "withKnownIssue { }", "// TODO"):
            self.write("Tests/T.swift", self.SUITE.replace("#expect(value == 2)", body))
            self.expect(1, "placeholder or skipped", "invariants")

    def test_new_invariant_in_the_plan_needs_a_row(self) -> None:
        self.write(".agents/specs/001-x/plan.md", PLAN + "- More. Proof: `cmd: swift test --filter MoreTests`\n")
        self.expect(1, "'MoreTests' has no row", "invariants")


class Docs(Fixture):
    def setUp(self) -> None:
        super().setUp()
        self.write("AGENTS.md", "[x](.agents/skills/x/SKILL.md)\n")
        self.write(".agents/skills/x/SKILL.md", "---\nname: x\ndescription: A skill for this test, long enough.\n---\n")
        self.write(".agents/specs/001-x/spec.md", "Source: ad-hoc\n## Goal\n## Non-goals\n")
        chunk = "## What exists\n## Chunks\n- **id:** `one`\n"
        self.write(".agents/specs/001-x/plan.md", PLAN + chunk)
        self.write(".agents/specs/001-x/tasks.md", "## Chunks\n| `one` | x |\n")

    def test_rules(self) -> None:
        self.expect(0, "document(s)", "docs")
        self.write("docs/a.md", "[b](gone.md)\n")
        self.expect(1, "broken link gone.md", "docs")
        self.write("docs/a.md", "Dit bestand wordt niet gebruikt.\n")
        self.expect(1, "reads as Dutch", "docs")
        self.write("docs/a.md", "Fine.\n")
        self.write(".agents/specs/001-x/tasks.md", "## Chunks\n| `two` | x |\n")
        self.expect(1, "chunk 'one' is not in both", "docs")
        (self.root / ".agents/specs/001-x/tasks.md").unlink()
        self.expect(1, "tasks.md is missing", "docs")

    def test_skill_outside_the_index(self) -> None:
        self.write("AGENTS.md", "nothing\n")
        self.expect(1, "does not list x", "docs")


class HookEnvironment(unittest.TestCase):
    def test_a_hooks_git_dir_stays_untouched(self) -> None:
        """A pre-push from a linked worktree sets GIT_DIR. The fixtures must not write to that repository."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        outer = Path(folder.name)

        def git(*args: str) -> str:
            return subprocess.run(["git", "-C", str(outer), *args], check=True, capture_output=True, text=True, env=ENV).stdout

        git("init", "-q", "-b", "main")
        git("-c", "user.name=Outer", "-c", "user.email=outer@example.org", "-c", "commit.gpgsign=false",
            "commit", "-q", "--allow-empty", "-m", "outer")
        config = git("config", "--local", "--list")

        result = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), "FileSize"],
            capture_output=True, text=True, env={**ENV, "GIT_DIR": str(outer / ".git")},
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(git("config", "--local", "--list"), config)
        self.assertEqual(git("branch", "--list", "work"), "")
        self.assertEqual(git("log", "--format=%s").strip(), "outer")


class AgentHook(unittest.TestCase):
    def run_hook(self, command: str) -> int:
        event = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})
        return subprocess.run([sys.executable, str(HOOK)], input=event, capture_output=True, text=True).returncode

    def test_blocks(self) -> None:
        for command in (
            "git commit -s -m 'feat: x'",
            "git commit -m x --no-verify",
            "git rebase --signoff main",
            "git commit -m 'feat: x\n\nCo-Authored-By: Claude <a@b.c>'",
            "git push --force origin work",
            "git push origin +work",
            "git push origin HEAD:main",
            "git stash",
            "git -C /x stash pop",
            "gh pr create --title x",
            "gh pr merge 3",
            f"gh pr edit 3 --body '{TICK}signing'",
            "git config core.hooksPath /dev/null",
            "bash <<'E'\ngit stash\nE",
            "git commit -F - <<'E'\nfeat: x\n\nCo-Authored-By: Claude <a@b.c>\nE",
            "cat > notes <<'E'\nfine\nE\ngit stash",
        ):
            self.assertEqual(self.run_hook(command), 2, command)

    def test_allows(self) -> None:
        for command in (
            "git commit -m 'feat: x'",
            "git push -u origin work",
            "git stash list",
            "gh pr create --draft --title x",
            "git status && git log --oneline",
            "swift test",
            "grep -rn 'git stash' docs",
            "write git-workflow <<'E'\ngit rebase --signoff origin/main\ngit stash\nE\nls",
        ):
            self.assertEqual(self.run_hook(command), 0, command)


if __name__ == "__main__":
    unittest.main(verbosity=0)
