# Native Files client (macOS first, iOS later)

Derived from [spec.md](./spec.md). Chunk layout. Server chunks land in this web repo; client chunks land in the new client repo `files-client` (see the spec's Repo and licence section).

## Goal

Ship a Swift File Provider client for the Drive on macOS, on a shared Swift Package core that also serves iOS later. Each chunk ends with something finished and testable. The sync model in the spec (no lost bytes, conditional writes, conflicts keep both sides, one traffic pacer) is built and proven in pure logic before it meets Finder.

## Budget

Draws from the per-IP request budget (the host bans above about 60 requests a minute) and, on iOS, from the extension's memory and background time. Displaces nothing in the browser budget as long as native cadence is added to it explicitly in `native-traffic-profile`. Also draws on a Mac for the Developer ID signing identity and notarisation, which do not exist yet.

## Non-goals

- Windows, Linux, Android clients.
- WebDAV as the sync base.
- Live collaborative editing from Finder.
- Selective-sync UI beyond Finder's Keep Downloaded.
- Anything that changes the web apps' behaviour.

## What exists

- The Drive has stable node ids, a change feed with tombstones, a per-file compare-and-swap write, chunked upload and ranged download. `path: .agents/specs/000-native-files-client/research/server-check.md:11`
- `FileNode/set` update accepts only `parentId`, `name`, `blobId`, `size`, `tagsAdd`, `tagsRemove`; there is no `modified`. `path: packages/api/app/Services/Jmap/FileNodes/FileNodeSetService.php:52`
- `FileNode/changes` always answers `hasMoreChanges: false` and ignores `maxChanges`. `path: packages/api/app/Services/Jmap/Methods/FileNodeChangesMethod.php:66`
- The refresh token only travels as an HttpOnly cookie. `path: packages/api/app/Http/Resources/Api/V1/AuthTokenResource.php:22`
- `POST /auth/refresh` reads only that cookie. `path: packages/api/app/Http/Controllers/Api/V1/Auth/RefreshController.php:23`
- Passport tokens are revoked per user through the existing revoker. `path: packages/api/app/Services/Auth/UserSessionRevoker.php:46`
- The traffic budget profiles and the `X-WGW-Traffic-Budget` header exist for browsers (`shared`: 30, 20, 10). `path: packages/api/app/Support/TrafficBudget.php:19`
- The push route has per-browser-id and per-account limiters; a client without a browser id lands in a shared bucket. `path: packages/api/app/Http/RateLimiting/JmapPushRateLimiters.php:35`
- The traffic budget spec lists native DAV clients as a non-goal. `path: .agents/specs/2284-traffic-budget/spec.md:13`
- The spike proved the File Provider path in Finder: browse, download on demand, create, edit, move, delete to Trash, chunked upload to 60 MB, remote changes in 1 to 2 s, offline create and resume, conflict copy. `path: .agents/specs/000-native-files-client/research/poc-findings.md:11`
- The spike proved content policy, evict, several domains, removeDomain with preserved dirty data, notAuthenticated recovery. `path: .agents/specs/000-native-files-client/research/poc-findings-step3.md:5`
- The spike core is Foundation-only and compiles as a package target for iOS 17. `path: .agents/specs/000-native-files-client/research/poc-findings.md:6`
- The web repo's licence is AGPL-3.0-or-later, with no CLA. `path: CONTRIBUTING.md:28`
- AGPL is stated as the only licence. `path: COMMERCIAL-LICENSE.md:3`

## Considered

Considered: WebDAV on `/files` — rejected, because file collections have no sync-collection report and no file id property. `path: .agents/specs/000-native-files-client/research/server-check.md:52`

Considered: a Nextcloud-client fork, and a cross-platform framework — rejected by Wouter before this spec; not reopened.

Considered: the older non-replicated `NSFileProviderExtension` — rejected, because the replicated extension gives the system the dirty tracking that principle 3 of the spec relies on.

Considered: a client-side durable outbox for user edits — rejected, because two sources of truth for dirty data is where sync clients lose files; the system's dirty tracking is the outbox.

Considered: the web app's JMAP sync code in `packages/apps` — rejected for reuse, because it is TypeScript; only its rules (tombstone handling, `cannotCalculateChanges`, push as a doorbell) are carried over.

Considered: the web traffic governor in `packages/apps/src/lib/traffic` — carried over as a design, not as code: the native pacer follows the same lanes (background, bulk, burst) and the same server-announced numbers.

Considered: setting JMAP state as the system's sync anchor — rejected, because the system's view must stay stable while a server batch is applied; our own revision counter does that.

Considered: an APNs relay in iOS v1 — moved to its own chunk after the Mac core, because a self-hosted server cannot push to an app signed by another team without a relay, and pull on open is correct without it.

Considered: a relay that stores registrations in a database — rejected in favour of a sealed handle the server sends along, because the relay has to be stateless.

Considered: a CLA, dual licensing, or a more permissive client licence — rejected by Wouter (2026-12-15) in favour of AGPL with an App Store exception and a DCO.

Considered: no manual pause in v1 — rejected by Wouter (2026-12-15); pause is chunk `app-pause-sync`.

## Affected packages

- packages/api (server chunks `native-*`)
- docs (traffic budget and JMAP push architecture notes, in the server chunks)
- the `files-client` repository (all other chunks)
- the push relay, a separate service (`native-wake-relay`)

## Dependencies

1. `agent-guardrails` first, then `client-repo-bootstrap`. No product code before both. The repo name is decided: `files-client`.
2. Client core, in this order: `core-jmap-client`, then `core-store-reconcile`, `core-conflict-rules` and `core-traffic-governor` in parallel.
3. `provider-read-only` needs `core-jmap-client` and `core-store-reconcile`.
4. `provider-write-path` needs `provider-read-only` and `core-conflict-rules`.
5. Server chunks `native-mtime`, `native-conditional-destroy`, `native-changes-paging`, `native-discovery` need nothing from the client and can run any time after the spec is approved. `native-auth-token` and `native-traffic-profile` likewise.
6. `app-sign-in-out` needs `provider-read-only` and `native-auth-token` and `native-discovery`.
7. `doorbell-host` needs `core-traffic-governor`, `provider-write-path` and `native-traffic-profile`.
8. `client-adopt-server-v1` needs `provider-write-path` and the server chunks `native-mtime`, `native-conditional-destroy`, `native-changes-paging`.
9. `team-roots-and-trash` needs `provider-write-path`.
10. `offline-policy-and-storage` needs `provider-write-path`.
11. `app-menubar-and-accounts` needs `app-sign-in-out`, `doorbell-host`, `offline-policy-and-storage`.
12. `scale-and-resilience` needs everything above except `mac-distribution` and `ios-shell`.
13. `mac-distribution` needs `app-menubar-and-accounts`; it can start earlier for signing and notarisation of the spike bundle.
14. `app-pause-sync` needs `doorbell-host` and `app-menubar-and-accounts`. V17 can be answered earlier, on the write-path build. `scale-and-resilience` and the first Mac release wait for this chunk.
15. `ios-shell` needs `scale-and-resilience` and the signing set-up from `mac-distribution`. It does not need the relay.
16. `native-wake-relay` comes after the Mac core (`scale-and-resilience`) and needs `native-auth-token`. No v1 chunk waits for it.

## Open decisions

Decided by Wouter on 2026-12-15 (text in the spec, Decisions):

- [x] D1 licence: AGPL-3.0-or-later with an App Store exception, DCO, no CLA — `client-repo-bootstrap`, `ios-shell`.
- [x] D2 repository name `files-client` — `client-repo-bootstrap`.
- [x] D3 iOS wake-ups: relay is the direction, v1 pulls on open — `ios-shell`, `native-wake-relay`.
- [x] D4 cadence 6, 15 and 60 s as starting values, the server decides — `native-traffic-profile`, `core-traffic-governor`.
- [x] D5 `Shared with me` only when there is a share, `Recovered`, conflict name — `provider-read-only`, `core-conflict-rules`.
- [x] D6 sign-out asks: upload first, keep a copy, discard — `app-sign-in-out`.
- [x] D7 Sparkle, after reading its licence notices — `mac-distribution`.
- [x] D8 manual pause in v1 — `app-pause-sync`.
- [x] D9 (2026-12-22) TLS 1.2 accepted with a lasting warning, not refused — `core-jmap-client`, `app-sign-in-out`.

Still open:

- [ ] O1 System Settings switch per domain or per app — blocks no chunk; `app-menubar-and-accounts` handles both outcomes.
- [ ] O2 web keep-offline list versus Keep Downloaded — blocks no chunk.
- [ ] L1 a lawyer reviews the App Store exception — blocks the App Store submission at the end of `ios-shell` and accepting outside contributions, not the start of any chunk.
- [ ] W1 where the relay code lives and who runs it — blocks `native-wake-relay` only.

## Invariants

Each one has a row in `.agents/invariants.json`. `swift test --filter` exits 0 when nothing matches, so the commands below prove nothing until the manifest says `required`; from then on the done gate checks that the tests really ran.

- No local bytes are lost: after any sequence of local edits, remote edits, deletes, moves, restarts and offline periods, every content the user wrote exists on the server or is still dirty on disk. A wrong change to a conflict rule or to reconcile drops a byte silently. Proof: `cmd: swift test --filter NoLostBytesModelTests`
- A write never overwrites a newer server version: a modify names its base version and a delete names the version seen. A wrong change turns a conflict into a silent overwrite. Proof: `cmd: swift test --filter ConflictRulesTests`
- Reconcile never wipes: after `cannotCalculateChanges` the store ends with the server's tree and the system saw ordinary changes, with no mass delete followed by re-create. A wrong change would mark every item deleted and risk dirty data. Proof: `cmd: swift test --filter ReconcileTests`
- Hidden dot folders and their descendants never reach the system. A wrong change shows `.notes` or `.attachments` in Finder. Proof: `cmd: swift test --filter HiddenPathFilterTests`
- Refresh is single-flight across processes: two processes holding the same refresh token produce one refresh. A wrong change logs the person out at random. Proof: `cmd: swift test --filter CrossProcessRefreshTests`
- The pacer never exceeds the announced budget when several domains and an upload run together. A wrong change gets the host IP banned. Proof: `cmd: swift test --filter TrafficGovernorTests`
- Sign-out never removes unsent files unless the person chose Discard, and a file saved while the dialog is open counts too. A wrong change deletes dirty data with the domain. Proof: `cmd: swift test --filter SignOutPolicyTests`
- Pausing loses nothing and sends nothing: while paused no request leaves for that domain, every local edit stays dirty, and resuming pulls the feed before any upload. A wrong change uploads against a stale version or drops an edit. Proof: `cmd: swift test --filter PauseSyncTests`
- A wake is only a hint: with wakes lost, doubled or forged, the client ends in the same state as with none. A wrong change makes sync depend on the relay. Proof: `cmd: swift test --filter WakeHintTests`
- After the server chunks land, the existing web apps still sync files: `FileNode/set` without `modified` and `destroy` without `expectedBlobId` behave as before. A wrong change breaks the Drive and Docs apps. Proof: `cmd: composer --working-dir=packages/api done-gate`
- The refresh cookie flow used by the web app still works after native sign-in is added. A wrong change logs every browser out. Proof: `cmd: composer --working-dir=packages/api done-gate`
- After each client chunk, `main` of the client repo still builds and passes `swift test`. Proof: `cmd: swift test`

## Chunks

Chunk kinds: **server** chunks change `packages/api` in the web repository (`WeGotWorkspace/WeGotWorkspace`). **client** chunks change this repository (`files-client`). **verify** chunks change nothing and prove things.

### Chunk 0: Agent guardrails

- **id:** `agent-guardrails`
- **Kind:** client
- **Skill:** developer
- **Inputs:** the invariants above, and the spec's Testing approach and Licence sections — `path: .agents/specs/000-native-files-client/spec.md:399`
- **Done when:** `AGENTS.md`, the skills named in the spec and `docs/human-gates.md` exist. `scripts/done-gate.sh` runs locally and in CI and covers: Swift 6 mode with warnings as errors, format and lint, file size with a ratchet, licences of Swift packages, the ban on analytics and crash SDKs, secrets, protected files (entitlements, `Info.plist`, signing, Keychain group), data-safety comments, commit messages and DCO sign-off, doc structure, and the invariants manifest. Every check has a self-test that turns it red. An invariant marked `required` without tests that ran fails the gate, and a `pending` one is printed as not proven. `Package.swift` has only the target `WGWCore` with one small test. The maintainer decided on the branch settings and the third-party skills.
- **Verify with:** `scripts/done-gate.sh`; `python3 scripts/checks/tests/test_checks.py`; CI green on the first pull request; the settings in `docs/ci-and-repo-settings.md` applied by the maintainer.
- **Parallel with:** the server chunks

### Chunk A: Client repo bootstrap

- **id:** `client-repo-bootstrap`
- **Kind:** client
- **Skill:** developer
- **Inputs:** spike code and layout — `path: .agents/specs/000-native-files-client/research/poc-findings.md:6`
- **Done when:** the repo has the layout from the spec, with the targets `WGWSync` and `WGWFileProviderKit` next to `WGWCore`, and the spike code is moved in and passes the done gate (Swift 6 mode, data-safety comments). The minimum macOS and iOS versions are confirmed. `LICENSE` gets the App Store exception (AGPL section 7) at the top, marked as awaiting legal review; the AGPL text itself and `CONTRIBUTING.md` are there already. The macOS and Linux CI jobs cover the new targets. The spike's ad-hoc build script still builds. Guardrails, CI and the licence and sign-off checks belong to `agent-guardrails`.
- **Verify with:** `scripts/done-gate.sh` on a clean clone, and CI green on both jobs.
- **Parallel with:** `native-mtime`, `native-conditional-destroy`, `native-changes-paging`, `native-discovery`, `native-auth-token`, `native-traffic-profile`

### Chunk B: JMAP client and contract harness

- **id:** `core-jmap-client`
- **Kind:** client
- **Skill:** testing
- **Inputs:** spike core files for the JMAP client, upload and download — `path: .agents/specs/000-native-files-client/research/poc-findings.md:6`
- **Done when:** `WGWCore` has the session, `FileNode` query, get, changes and set, `BlobAssembly` with resume, ranged download, quota, error mapping per the spec's error table, and an `AuthProvider` protocol (the spike password flow is test-only). Contract tests run against a local stack and cover every call in the operations table, with capability detection so the client works before the server chunks land. Each connection reports its negotiated TLS version, and a server with nothing newer than TLS 1.1 maps to its own error (D9, V22).
- **Verify with:** `swift test --filter ContractTests` against the local stack.
- **Parallel with:** none

### Chunk C: Store and reconcile

- **id:** `core-store-reconcile`
- **Kind:** client
- **Skill:** testing
- **Inputs:** the change feed rules — `path: .agents/specs/000-native-files-client/research/server-check.md:36`
- **Done when:** the SQLite store, `change_log` and anchor logic, pull, reconcile (no wipe), hidden-path filter including descendants, self-ring adoption of `newState`, anchor expiry and compaction, and rebuild on corruption exist, with tests including interrupted reconcile and a 20 000-node tree.
- **Verify with:** `swift test --filter 'ReconcileTests|HiddenPathFilterTests|StoreTests'`
- **Parallel with:** `core-conflict-rules`, `core-traffic-governor`

### Chunk D: Conflict rules

- **id:** `core-conflict-rules`
- **Kind:** client
- **Skill:** testing
- **Inputs:** rules R1 to R10 — `path: .agents/specs/000-native-files-client/spec.md:130`
- **Done when:** conflict decisions are pure functions with a table-driven test per rule, the conflict naming, the `Recovered` placement, and the model-based test of the no-lost-bytes invariant against a fake server.
- **Verify with:** `swift test --filter 'ConflictRulesTests|NoLostBytesModelTests'`
- **Parallel with:** `core-store-reconcile`, `core-traffic-governor`

### Chunk E: Traffic governor

- **id:** `core-traffic-governor`
- **Kind:** client
- **Skill:** testing
- **Inputs:** budget profiles and header — `path: packages/api/app/Support/TrafficBudget.php:19`
- **Done when:** the cross-process pacer (lanes, announced numbers, shared backoff file with lock), the doorbell cadence tiers and the multi-domain cap, clamping to a longer interval announced by the server, wake jitter, and the single-flight refresh lock exist with tests that run several processes.
- **Verify with:** `swift test --filter 'TrafficGovernorTests|CrossProcessRefreshTests'`
- **Parallel with:** `core-store-reconcile`, `core-conflict-rules`

### Chunk F: Read-only File Provider on macOS

- **id:** `provider-read-only`
- **Kind:** client
- **Skill:** developer
- **Inputs:** spike extension — `path: .agents/specs/000-native-files-client/research/poc-findings.md:7`
- **Done when:** an Xcode project with the host, the extension and shared kit targets; a domain shows Personal, one folder per Team, Trash, and Shared with me only while there is at least one share (V18); folders list from the store; files download on demand; the working set signals from the store. Everything is read-only. A scripted mount test passes on a real domain.
- **Verify with:** the mount test script (list, open, hash compare, `ls -lO`), run by the author first.
- **Parallel with:** none

### Chunk G: Write path

- **id:** `provider-write-path`
- **Kind:** client
- **Skill:** developer
- **Inputs:** the operations table and conflict rules — `path: .agents/specs/000-native-files-client/spec.md:112`
- **Done when:** create, modify, rename, move, delete-to-Trash, restore, chunked upload with resume, conflicts R1 to R7 with the local folder refreshed after R1 (V8), reachability resume (V15), and rename during upload (V7) are proven on a real mount, offline and online, with a second actor through the API.
- **Verify with:** the mount test script write cases, plus `swift test`.
- **Parallel with:** none

### Chunk H: Native sign-in (server)

- **id:** `native-auth-token`
- **Kind:** server
- **Skill:** api
- **Inputs:** cookie-only refresh token — `path: packages/api/app/Http/Resources/Api/V1/AuthTokenResource.php:22`
- **Done when:** a native client can sign in with authorization code plus PKCE through the existing login page (including two-step verification), receives access and refresh tokens in the body with a device label, refreshes with the refresh token in the body, and the person can list and revoke devices in Settings. The cookie flow for browsers is unchanged. The OpenAPI file and the done gate pass.
- **Verify with:** `composer --working-dir=packages/api done-gate`
- **Parallel with:** `native-mtime`, `native-conditional-destroy`, `native-changes-paging`, `native-discovery`, `native-traffic-profile`

### Chunk I: Client modified time (server)

- **id:** `native-mtime`
- **Kind:** server
- **Skill:** api
- **Inputs:** update properties without `modified` — `path: packages/api/app/Services/Jmap/FileNodes/FileNodeSetService.php:52`
- **Done when:** `FileNode/set` create and update accept `modified`, store it as the file's mtime, clamp values more than a day in the future to now, and advertise it so a client can detect it. Version check and version history behave as before.
- **Verify with:** `composer --working-dir=packages/api done-gate`
- **Parallel with:** the other server chunks

### Chunk J: Conditional destroy (server)

- **id:** `native-conditional-destroy`
- **Kind:** server
- **Skill:** api
- **Inputs:** destroy without a version check — `path: .agents/specs/000-native-files-client/research/server-check.md:65`
- **Done when:** `destroy` accepts `expectedBlobId` behind the existing version-check capability and answers a per-object `versionMismatch` instead of deleting.
- **Verify with:** `composer --working-dir=packages/api done-gate`
- **Parallel with:** the other server chunks

### Chunk K: Paged changes (server)

- **id:** `native-changes-paging`
- **Kind:** server
- **Skill:** api
- **Inputs:** feed ignores `maxChanges` — `path: packages/api/app/Services/Jmap/Methods/FileNodeChangesMethod.php:66`
- **Done when:** `FileNode/changes` honours `maxChanges` and returns `hasMoreChanges` and a usable intermediate state, and the query is scoped to the caller's roots so cost no longer follows server-wide writes. The web apps' use of the feed is unchanged.
- **Verify with:** `composer --working-dir=packages/api done-gate`
- **Parallel with:** the other server chunks

### Chunk L: Native clients in the traffic budget (server)

- **id:** `native-traffic-profile`
- **Kind:** server
- **Skill:** api
- **Inputs:** browser-only budget and limiter — `path: packages/api/app/Http/RateLimiting/JmapPushRateLimiters.php:35`
- **Done when:** the budget document has a native section (starting cadences 6, 15 and 60 s); the server announces a doorbell interval and a wake jitter that grow with the number of native devices it sees on one IP, the push route accepts a native device id in its own bucket, the budget header carries what a native pacer needs, and `docs/architecture/jmap-push.md` and the traffic budget notes describe how a browser, a Mac and a phone share one IP. The shape of the native wake channel (S6) is recorded there, without building it. The office scenario passes: 15 simulated Macs with two domains each behind one IP stay at or under 60 requests in any minute, idle, partly active, and all waking at once.
- **Verify with:** `composer --working-dir=packages/api done-gate`, and the office scenario run counted in the server log.
- **Parallel with:** the other server chunks

### Chunk M: Discovery and contract version (server)

- **id:** `native-discovery`
- **Kind:** server
- **Skill:** api
- **Inputs:** the session is behind auth — `path: .agents/specs/000-native-files-client/research/server-check.md:104`
- **Done when:** a public document gives workspace name, contract version, auth endpoints and minimum client version, if nothing like it exists (checked first); the JMAP session carries the contract version; the web repo has a mirror contract test listing the calls the client uses.
- **Verify with:** `composer --working-dir=packages/api done-gate`
- **Parallel with:** the other server chunks

### Chunk N: Sign-in, sign-out, accounts core

- **id:** `app-sign-in-out`
- **Kind:** client
- **Skill:** developer
- **Inputs:** spike findings for `notAuthenticated` and `removeDomain` — `path: .agents/specs/000-native-files-client/research/poc-findings-step3.md:29`
- **Done when:** `ASWebAuthenticationSession` sign-in with PKCE, Keychain items in a shared access group, domain add and remove, sign-out with the unsent count (V21) and Upload first, Keep a copy or Discard with the preselection per device profile and the shared-device warning, a recount just before removal, device revoke, `notAuthenticated` and recovery with `signalErrorResolved`, and a minimal accounts window. The TLS 1.2 warning and the too-old-encryption problem show as the spec says (D9, V22). V2 is checked on a real Mac. This chunk is UI: a person reviews it before merge.
- **Verify with:** `swift test --filter SignOutPolicyTests` and the manual sign-out and revoked-token checklist.
- **Parallel with:** `core-traffic-governor` follow-up work only

### Chunk O: Doorbell host

- **id:** `doorbell-host`
- **Kind:** client
- **Skill:** developer
- **Inputs:** spike host poll — `path: .agents/specs/000-native-files-client/research/poc-findings.md:8`
- **Done when:** the host polls one doorbell per domain through the pacer, rings the extension with `signalEnumerator`, handles wake and network change with jitter, and a measured idle run stays inside the cadence numbers with two domains.
- **Verify with:** a measured run against the local stack with the server log cross-checked, as in the traffic budget harness.
- **Parallel with:** none

### Chunk P: Adopt server v1

- **id:** `client-adopt-server-v1`
- **Kind:** client
- **Skill:** developer
- **Inputs:** server chunks `native-mtime`, `native-conditional-destroy`, `native-changes-paging`
- **Done when:** the client sends the file's own `modified`, uses conditional destroy for "Delete Immediately", pages the feed, and every one of these still works against a server without them (capability detection).
- **Verify with:** `swift test --filter ContractTests` against both server versions.
- **Parallel with:** none

### Chunk Q: Team roots and Trash

- **id:** `team-roots-and-trash`
- **Kind:** client
- **Skill:** developer
- **Inputs:** Team roots in one account — `path: .agents/specs/000-native-files-client/research/poc-findings-step3.md:34`
- **Done when:** V9 and V10 are answered by a run on a real mount, Team folders are read-write with correct Team names, the trash container lists each writable root's `.Trash`, and restore works.
- **Verify with:** the mount test script Team cases, run with a second member account.
- **Parallel with:** `offline-policy-and-storage`

### Chunk R: Offline policy and storage

- **id:** `offline-policy-and-storage`
- **Kind:** client
- **Skill:** developer
- **Inputs:** content policy findings — `path: .agents/specs/000-native-files-client/research/poc-findings-step3.md:5`
- **Done when:** On demand and Keep everything with maximum file size and storage cap apply through `contentPolicy` with the rule revision re-announce; the storage overview and Free up space work through the materialized-items enumerator (V12); V16 is answered. This chunk has settings UI: a person reviews it before merge.
- **Verify with:** `swift test --filter OfflineRulesTests` and the mount test script policy cases.
- **Parallel with:** `team-roots-and-trash`

### Chunk S: Menu bar app and accounts screen

- **id:** `app-menubar-and-accounts`
- **Kind:** client
- **Skill:** developer
- **Inputs:** the system switch finding — `path: .agents/specs/000-native-files-client/research/poc-findings-step3.md:21`
- **Done when:** the menu bar app starts at login, shows per-domain status and the needs-attention list, the accounts screen has the columns from the spec and Add workspace with the system switch step (both O1 outcomes), notifications are coalesced per kind, and V1 is answered. A person reviews it before merge.
- **Verify with:** the manual onboarding checklist on a clean Mac user account.
- **Parallel with:** none

### Chunk T: Scale and resilience

- **id:** `scale-and-resilience`
- **Kind:** verify (with fixes)
- **Skill:** testing
- **Inputs:** the verification table — `path: .agents/specs/000-native-files-client/spec.md:410`
- **Done when:** V3, V4, V5, V6 and V11 are run on a real Mac against the local stack with their findings and fixes recorded in the spec.
- **Verify with:** the scripted scale runs plus the written checklist.
- **Parallel with:** none

### Chunk U: Mac distribution

- **id:** `mac-distribution`
- **Kind:** client
- **Skill:** developer
- **Inputs:** signing finding — `path: .agents/specs/000-native-files-client/research/poc-findings.md:39`
- **Done when:** Developer ID signing with hardened runtime, the keychain access group and app group in a real build, notarisation with `notarytool` and a DMG are done, the licence notices of Sparkle and the components it bundles are read and recorded as AGPL-compatible before it is added, an update from one notarised build to the next works, and V14 is answered on a clean Mac.
- **Verify with:** install the notarised build on a Mac that has never run the spike.
- **Parallel with:** `scale-and-resilience`

### Chunk V1: iOS shell

- **id:** `ios-shell`
- **Kind:** client
- **Skill:** developer
- **Inputs:** core iOS compile — `path: .agents/specs/000-native-files-client/research/poc-findings.md:27`
- **Done when:** the iOS app and extension share the kit, on-demand only, with foreground refresh, a sign-in that works on iPhone, and V13 answered on a real iPhone. It ships without push wake-ups. The lawyer's review of the exception (L1) is done before the App Store submission.
- **Verify with:** a TestFlight build run on a real iPhone against the local stack.
- **Parallel with:** none

### Chunk W: Pause syncing

- **id:** `app-pause-sync`
- **Kind:** client
- **Skill:** developer
- **Inputs:** the pause rules — `path: .agents/specs/000-native-files-client/spec.md:249`
- **Done when:** V17 is answered first and the route (framework disconnect or client-side pause) is recorded in the spec. The menu bar pauses and resumes one workspace or all; the state survives quitting and a restart; the status shows Paused by you with Resume, apart from power saving; no request leaves for a paused domain; local files open and edits stay dirty; resuming pulls the feed first. Sign-out while paused works. A person reviews the UI before merge.
- **Verify with:** `swift test --filter PauseSyncTests` and the mount test script pause cases, with the server log showing no requests while paused.
- **Parallel with:** `mac-distribution`

### Chunk X: Push relay and wake channel (server)

- **id:** `native-wake-relay`
- **Kind:** server
- **Skill:** security
- **Inputs:** the channel and relay design — `path: .agents/specs/000-native-files-client/spec.md:310`
- **Done when:** the server has the per-device wake channel with registration by the app, removal on device revoke, and a setting to turn it off. The stateless relay holds the APNs key, accepts only a sealed handle with its secret, has rate limits, and logs and sends no content. The client registers itself and treats a wake as "pull now". With the relay off or down, sync falls back to pull on open and the doorbell. V19 and V20 are answered on real devices.
- **Verify with:** `composer --working-dir=packages/api done-gate`, `swift test --filter WakeHintTests`, and a wake on a real iPhone.
- **Parallel with:** `ios-shell`

- **Chunk V: Cross-chunk verify** — read-only verifier subagent; prompt from [developer/multitask-verifier.md](../../skills/developer/multitask-verifier.md); `done-when`: verifier `PASS` or `PASS_WITH_NITS` and parent ran [done-checklist](../../skills/developer/done-checklist.md).

## Test plan

- [ ] Pure logic: table-driven tests per conflict rule, reconcile, store, pacer, offline rules.
- [ ] Model-based test of the no-lost-bytes invariant with a fake server.
- [ ] Contract suite from the core against a local stack, with and without each server capability.
- [ ] Server: OpenAPI, then a failing feature test, then the change, then `composer done-gate` (for the `native-*` chunks).
- [ ] Scripted mount tests on a real File Provider domain, with a second actor through the API.
- [ ] Manual Finder checklist (context menu, signed-out display, onboarding switch, notarised install) run by Wouter.
- [ ] Office scenario: 15 simulated Macs with two domains each behind one IP, counted in the server log.
- [ ] Pause: no requests while paused, nothing lost, feed first on resume.
- [ ] Cold start: every sync test also on an empty store.
- [ ] Real iPhone for everything V13 names.

## Doc updates (only if user wants)

- `docs/architecture/jmap-push.md` and the traffic budget notes get a native section in `native-traffic-profile`.
- A short `docs/architecture` note for the native client contract, once the Epic exists.
