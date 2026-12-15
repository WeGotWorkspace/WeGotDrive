# Engineering tasks — Native Files client

**Not** a copy of any GitHub issue checklist. This file tracks **which agent/chunk implements which technical piece** for multitask and worktree handoffs.

Source spec: [spec.md](./spec.md)
Source plan: [plan.md](./plan.md)

Do not record chunk completion here. The GitHub issue and the test or file that proves the claim are the record.

## Chunks

Where: **server** = this web repo, **client** = the `files-client` repo. UI chunks wait for Wouter's review before merge.

| id | where | owner / agent | skill | key paths | verify command |
|----|-------|---------------|-------|-----------|----------------|
| `agent-guardrails` | client | builder | developer | `AGENTS.md`, `.agents/`, `scripts/`, `.githooks/`, `.github/`, `.claude/`, `docs/`, `Package.swift` (one target) | `scripts/done-gate.sh`, then CI green and settings applied by Wouter |
| `client-repo-bootstrap` | client | builder | developer | `Package.swift`, `Sources/`, `App/`, `LICENSE` (App Store exception) | `scripts/done-gate.sh` and CI green |
| `core-jmap-client` | client | builder | testing | `Sources/WGWCore/`, `Tests/` | `swift test --filter ContractTests` |
| `core-store-reconcile` | client | builder | testing | `Sources/WGWSync/` | `swift test --filter 'ReconcileTests\|HiddenPathFilterTests\|StoreTests'` |
| `core-conflict-rules` | client | builder | testing | `Sources/WGWSync/Conflict*` | `swift test --filter 'ConflictRulesTests\|NoLostBytesModelTests'` |
| `core-traffic-governor` | client | builder | testing | `Sources/WGWCore/Traffic*` | `swift test --filter 'TrafficGovernorTests\|CrossProcessRefreshTests'` |
| `provider-read-only` | client | builder | developer | `App/Extension/`, `App/Mac/`, `Sources/WGWFileProviderKit/` | mount test script, read cases |
| `provider-write-path` | client | builder | developer | `Sources/WGWFileProviderKit/` | mount test script, write cases, `swift test` |
| `native-auth-token` | server | builder | api | `packages/api/app/Http/Controllers/Api/V1/Auth/`, `packages/api/app/Services/Auth/`, `packages/api/openapi/openapi.json` | `composer --working-dir=packages/api done-gate` |
| `native-mtime` | server | builder | api | `packages/api/app/Services/Jmap/FileNodes/FileNodeSetService.php` | `composer --working-dir=packages/api done-gate` |
| `native-conditional-destroy` | server | builder | api | `packages/api/app/Services/Jmap/FileNodes/FileNodeSetService.php` | `composer --working-dir=packages/api done-gate` |
| `native-changes-paging` | server | builder | api | `packages/api/app/Services/Jmap/Methods/FileNodeChangesMethod.php`, `packages/api/app/Services/Jmap/FileNodes/FileNodeChangeFeed.php` | `composer --working-dir=packages/api done-gate` |
| `native-traffic-profile` | server | builder | api | `packages/api/app/Support/TrafficBudget.php`, `packages/api/app/Http/RateLimiting/JmapPushRateLimiters.php`, `docs/architecture/jmap-push.md` | `composer --working-dir=packages/api done-gate` + office scenario (15 Macs, one IP) |
| `native-discovery` | server | builder | api | `packages/api/routes/api.php`, `packages/api/openapi/openapi.json` | `composer --working-dir=packages/api done-gate` |
| `app-sign-in-out` | client | builder | developer | `App/Mac/` | `swift test --filter SignOutPolicyTests` + manual checklist (UI review) |
| `doorbell-host` | client | builder | developer | `App/Mac/` | measured idle run against the local stack |
| `client-adopt-server-v1` | client | builder | developer | `Sources/WGWCore/`, `Sources/WGWFileProviderKit/` | `swift test --filter ContractTests` on old and new server |
| `team-roots-and-trash` | client | builder | developer | `Sources/WGWFileProviderKit/` | mount test script, Team cases |
| `offline-policy-and-storage` | client | builder | developer | `Sources/WGWSync/Offline*`, `App/Mac/` | `swift test --filter OfflineRulesTests` + mount policy cases (UI review) |
| `app-menubar-and-accounts` | client | builder | developer | `App/Mac/` | manual onboarding checklist on a clean user (UI review) |
| `app-pause-sync` | client | builder | developer | `App/Mac/`, `App/Extension/`, `Sources/WGWSync/` | `swift test --filter PauseSyncTests` + mount pause cases (UI review) |
| `scale-and-resilience` | client | builder, then verifier | testing | `scripts/scale/` | scripted scale runs + checklist |
| `mac-distribution` | client | builder | developer | `App/`, release scripts | install the notarised build on a clean Mac |
| `ios-shell` | client | builder | developer | `App/iOS/` | TestFlight build on a real iPhone |
| `native-wake-relay` | server | builder | security | `packages/api/` (wake channel), the relay service, `Sources/WGWCore/` (registration) | `composer --working-dir=packages/api done-gate`, `swift test --filter WakeHintTests`, a wake on a real iPhone |

## Notes

- Chunk `id` values match `plan.md`.
- `agent-guardrails` comes before every client chunk. A chunk that delivers an invariant sets it to `required` in `.agents/invariants.json`.
- Order: server chunks can start as soon as the spec is approved; client order follows the Dependencies list in `plan.md`.
- `native-wake-relay` is the exception: it comes after the Mac core and blocks no v1 chunk.
- The other server chunks are independent of each other and touch different files except `native-mtime` and `native-conditional-destroy`, which share `FileNodeSetService.php`; run those two one after the other.
- Before any chunk starts, check that none of its open decisions in `plan.md` is still unchecked. O1, O2 and L1 block no chunk from starting.
- No time estimates; sizes only: small (`native-mtime`, `native-conditional-destroy`, `native-discovery`, `client-adopt-server-v1`), medium (most, also `agent-guardrails`), large (`core-store-reconcile`, `provider-write-path`, `app-menubar-and-accounts`, `scale-and-resilience`, `ios-shell`, `native-wake-relay`).
- On scope change: update the Epic first (once it exists), then re-sync spec, plan and tasks and the `Source:` line in spec.md.
