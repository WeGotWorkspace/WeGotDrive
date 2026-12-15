#!/usr/bin/env bash
# Run once per clone: use the committed git hooks.
set -euo pipefail
cd "$(dirname "$0")/.."
git config core.hooksPath .githooks
echo "Git hooks: .githooks (commit-msg, pre-commit, pre-push)"
