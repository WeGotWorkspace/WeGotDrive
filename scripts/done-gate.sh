#!/usr/bin/env bash
# The done gate. CI runs this same script, so green here means green there, except for
# what only a pull request has (its description) and what only a person can do (sign-off).
#
#   scripts/done-gate.sh               everything
#   scripts/done-gate.sh --no-swift    the checks that need no Swift toolchain
#   scripts/done-gate.sh --swift-only  only the steps that need it
#   --require-signoff                  a missing DCO sign-off fails (pre-push and CI)
#   --skip-commits                     no branch to judge (a push to main)
#
# GATE_BASE sets the commit to compare with (default: where the branch left origin/main).
set -uo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1

static=1 swift=1 commits=1 signoff=""
for arg in "$@"; do
  case "$arg" in
    --no-swift) swift=0 ;;
    --swift-only) static=0 ;;
    --require-signoff) signoff="--require-signoff" ;;
    --skip-commits) commits=0 ;;
    *) echo "unknown option: $arg" >&2; exit 2 ;;
  esac
done

failed=() waiting=() passed=0
step() {
  local name="$1"; shift
  echo "── $name"
  "$@"
  case $? in
    0) passed=$((passed + 1)) ;;
    3) waiting+=("$name") ;;
    *) failed+=("$name") ;;
  esac
}
check() { step "$1" python3 "scripts/checks/$1.py" "${@:2}"; }

if [ "$static" = 1 ]; then
  step "self-tests" python3 scripts/checks/tests/test_checks.py
  check docs
  check file_size
  check dependencies
  check secrets
  check source_rules
  check protected
  [ "$commits" = 1 ] && check commits ${signoff:+"$signoff"}
  [ "$swift" = 0 ] && check invariants
fi

if [ "$swift" = 1 ]; then
  if ! command -v swift >/dev/null; then
    echo "swift is not installed; use --no-swift to skip on purpose" >&2
    failed+=("swift toolchain")
  else
    report=".build/gate/report"
    rm -rf .build/gate && mkdir -p .build/gate
    check swift_settings
    paths=(Package.swift Sources Tests)
    [ -d App ] && paths+=(App)
    step "format and lint" swift format lint --strict --recursive "${paths[@]}"
    step "build" swift build --build-tests
    step "test" swift test --xunit-output "$report.xml"
    check invariants --report "$report-swift-testing.xml"
  fi
fi

echo
echo "passed: $passed"
[ ${#waiting[@]} -gt 0 ] && echo "WAITING FOR A HUMAN: ${waiting[*]}"
if [ ${#failed[@]} -gt 0 ]; then
  printf 'FAILED: %s\n' "${failed[@]}"
  exit 1
fi
[ ${#waiting[@]} -gt 0 ] && echo "The gate found no failure. It is not done until a person did the items above."
exit 0
