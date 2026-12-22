Source: ad-hoc

# Native Files client (macOS first, iOS later)

Spike notes this spec rests on are kept next to it: [research/server-check.md](./research/server-check.md) (what the Drive server offers), [research/poc-findings.md](./research/poc-findings.md) (Finder proof of concept) and [research/poc-findings-step3.md](./research/poc-findings-step3.md) (auto-download, evict, several domains, remove domain, not-signed-in, Teams). The spike code (`spikes/files-client/`, about 1300 lines of Swift) moves to the new client repo, `files-client`.

No GitHub Epic exists yet. When one is filed, rename this folder to `<epic>-native-files-client`, set `Source: #<epic> (body-hash: ...)`, and re-sync.

## Goal

A native Files client for the Drive, written in Swift on Apple's File Provider framework: the workspace appears in Finder (and later in the Files app on iPhone and iPad) as real folders, with files that download when opened, upload when saved, and sync both ways. It runs against the Drive's own JMAP FileNode API (not WebDAV), supports several workspaces and accounts at once, and follows the same offline words as the web app (`lean` = on demand, `full` = keep everything, Epic #2642).

The hard part is not the screens. It is a sync model that never silently loses a byte. Section [Sync model](#sync-model) fixes that model, platform-independent, so the Mac and iOS shells share it.

## Decisions already made (not reopened here)

- Build it ourselves in Swift with `NSFileProviderReplicatedExtension`. No Nextcloud fork, no cross-platform framework.
- Own Drive API, no WebDAV: WebDAV has no change feed and no file id for files (research/server-check.md, "Not an option: WebDAV").
- Mac first, iOS later. A shared Swift Package core without macOS-only APIs (API client, auth, sync state, conflict rules, policy). The File Provider extension is mostly shared. Each platform has its own shell: a menu bar app on the Mac, a normal app on iOS.
- iOS limits (memory, background time) count from the first line of the sync model: no design choice in the core may need a long-lived process, a held connection, or whole files in memory.

- Product decisions D1 to D8 of 2026-12-15 and D9 of 2026-12-22: see [Decisions](#decisions-2026-12-15).

## Non-goals

- Selective sync as a separate concept: Finder's own Keep Downloaded / Remove Download is the per-folder control.
- Syncing Docs, Sheets, Notes content live. A Drive file is a file; a native save is an outside write for the server (version history seals the old content).
- Locks, WebDAV, a Windows or Linux client, Android.
- Encrypting data at rest beyond what the OS gives (FileVault, data protection).
- Guests and external collaborators as native users (they have a narrow account; not a client case).
- Syncing the offline setting between devices or storing it on the server (same as #2642).
- Mail, Calendar, Contacts sync (they have DAV and their own clients).

## Terms

| Term | Meaning |
|------|---------|
| Workspace | One server installation, reached by its address. |
| Account | One person's login on a workspace. |
| Domain | One File Provider domain = one workspace plus one account. Own Finder sidebar row, own extension process, own login. |
| Root | A parentless node the account can see: Personal (`users/<me>`), one per Team (`groups/<slug>`), and share roots (a shared node whose parent the person cannot see). |
| Node | A file or folder on the server, with a stable `node_id`. |
| Materialized | The item has content (or a folder listing) on disk. The opposite is `dataless`. |
| Dirty | The system holds a local change the server has not acknowledged. |
| Base version | The `blobId` a local edit started from, which the system remembers as the item's content version. |

## Layout the user sees

One domain per workspace and account. Inside a domain, the top level has:

- **Personal**: the account's own tree.
- **One folder per Team** the person belongs to, named by the Team's display name.
- **Shared with me**: share roots (nodes shared to the person whose parent is invisible; `FileNodeAccountSupport::rootsFor` returns them as roots, see research/server-check.md section 6). Their `parentId` points to a folder the person cannot see, so the client places them itself. They are read-only unless `myRights` says otherwise. The folder exists only while there is at least one share root: the first share adds it, the last one that goes away removes it, both as ordinary `change_log` rows for the synthetic item. Whether the system accepts a synthetic item that comes and goes like this is V18.
- **Trash**: the system trash container; it lists the `.Trash` folder of each root the person can write to.

This follows personal-only individual sharing (2026-11-26) and Teams visibility (2026-11-04): per-person grants exist only on personal files; Team and Project things are reached through Team membership; people only see Teams they belong to. Projects are not a level in the tree (they are folders inside a Team root).

Synthetic items (they have no node): the domain root, "Shared with me", and the trash container. All other item identifiers are the server's `node_id`.

Hidden folders (`.notes`, `.attachments`, any dot segment except `.Trash`) never appear. The feed contains them (research/server-check.md section 2), so the core drops them, and also drops their descendants by remembering the ids of hidden folders.

## Sync model

This section is platform-independent. "System" means the File Provider framework of Apple; everything else is the shared core.

### Principles

1. **Never lose local bytes.** A byte the user wrote is released (evicted, overwritten, or deleted from disk) only after the server acknowledged a node that holds exactly those bytes, or after the user explicitly discarded it. No automatic path drops dirty data, including sign-out, domain removal, conflicts, and errors.
2. **The server is the truth for the tree and for content versions. The system's own database is the truth for what is on disk and what is dirty.** The client's local store is a cache of the first. It is always rebuildable from the server. Losing it loses no user data.
3. **No client-side outbox for user edits.** The system tracks dirty items and calls `createItem`, `modifyItem` and `deleteItem` again until the extension succeeds. The client keeps only upload-session progress (which parts of a chunked upload the server holds), and that is an optimisation: losing it means re-uploading parts.
4. **Every write is conditional.** A modify names the base version; a delete names the version the user saw. A mismatch is a conflict, never an overwrite.
5. **Conflicts keep both sides.** The server's version stays where it is. The losing local content becomes a new file next to it. Nothing is merged, and nothing is dropped.
6. **Everything that talks to the server goes through one pacer** (see [Traffic](#traffic)).

### Identity and versions

- **Item identity** = `node_id` (opaque, random, survives rename, move and content replace; research/server-check.md section 1). Synthetic items use fixed identifiers prefixed `wgw:`.
- **Content version** = `blobId` (`fnb-<nodeId>-<8 hex of sha256>`). It changes with content. The system's `contentVersion` for an item is the `blobId` bytes.
- **Metadata version** = a hash of `parentId`, `name`, `myRights`, and the offline-rule revision of the domain (see [Offline policy](#offline-policy)). Raising the rule revision is how a policy change re-announces items.
- **Version token strength**: 8 hex characters of the content hash. A false "unchanged" has odds of about one in four billion per conflicting write. Accepted; the client records it here and does not rely on the token for integrity of downloads (it verifies size, and the hash when the server sends `ETag`).
- **Hash pending**: a node whose true hash is still being computed fails every version check (research/server-check.md section 3). The client treats `versionMismatch` on such a node as "retry later", not as a conflict.

### Local state (per domain, in the app group container)

A SQLite database, one per domain, owned by the core (the iOS extension and the Mac extension both read it):

| Table | Holds |
|-------|-------|
| `node` | id, parentId, rootId, name, nodeType, blobId, size, modified, myRights, hidden flag. Metadata only, no content. |
| `sync_state` | JMAP state string for `FileNode`, scope hash, whether a full reconcile is running, last successful pull time. |
| `change_log` | monotonic `rev`, item id, `upsert` or `delete`. This is what the system's sync anchor points into. |
| `upload_session` | item id, assembly id, next part index, part size, content hash: resume data for chunked uploads only. |
| `conflict_log` | what was kept, where, when, on which device. Feeds the "needs attention" list. Never deleted automatically. |
| `rule_revision` | revision number of the offline rules. |

Rules for the store:

- Written only inside one transaction per server batch; the system sees a change only after the transaction commits and `signalEnumerator(.workingSet)` runs.
- Deleting the database is always safe (principle 2). A corrupt or newer-schema database is dropped and rebuilt by a full reconcile.
- Several processes (host, extension per domain) open it; SQLite WAL mode with busy timeouts. A domain's extension is the only writer for `node` and `change_log`; the host only reads, and asks the extension to pull by `signalEnumerator`.

### Sync anchor and the change feed

- The system's `NSFileProviderSyncAnchor` is **our own `rev` counter**, not the JMAP state. `enumerateChanges(from:)` answers from `change_log` rows with `rev` greater than the anchor. This keeps the system's view stable while we apply server batches, and lets us repair the store without lying to the system.
- **Pull** = `FileNode/changes` since the stored state, then `FileNode/get` for the returned ids in batches of up to 500, then one transaction: upsert or delete rows, append `change_log`, store the new state. If the feed answers `hasMoreChanges`, repeat before signalling. Until the server pages the feed (server chunk `native-changes-paging`), one response may be large; the core processes it in id batches and a single transaction.
- **`cannotCalculateChanges`** (Team join or leave, grant change, state older than the tombstone horizon of 30 days) starts a **reconcile**, never a wipe: walk the whole tree with the keyset query (`asOfState`, `idAfter`), build the new id set, compare with `node`, write `upsert` for new or different rows and `delete` for rows that are gone, then store the new state. The system sees ordinary changes. If a reconcile is interrupted, the old state stays and the next start redoes it.
- **Moves out of sight** arrive as `destroyed`; the client turns them into `delete` entries. If the person has dirty local changes under such a node, see conflict rule R2.
- **Self-rings**: a successful `FileNode/set` returns `oldState` and `newState`. If `oldState` equals the stored state, the client adopts `newState` without a pull (nothing foreign happened in between); otherwise it pulls. The doorbell ring that follows its own write then finds the state already known and costs nothing.
- **Anchor expiry**: if the system asks for a rev the log no longer holds (log compacted, or the store was rebuilt), the extension answers `syncAnchorExpired`; the system re-enumerates and the client answers from `node`.
- The change log is compacted to the oldest anchor the system could still hold plus a margin; the minimum kept is the last 10 000 rows.

### Operations: what each system call does on the server

| System call | Server calls | Conditional on |
|-------------|--------------|----------------|
| `enumerateItems` for a folder | none; answered from `node`, plus one coalesced pull (at most one per 3 s per domain) so opening a folder is fresh without fast polling | |
| `fetchContents` | `GET` download with `Range`, to a temp file, size check, then hand to the system | |
| `createItem` (folder) | `FileNode/set` create | name must not exist; on `alreadyExists`, see R4 |
| `createItem` (file) | upload blob (single part or BlobAssembly), then `FileNode/set` create with the blob and the file's own modified time | name must not exist; R4 |
| `modifyItem`, content | upload blob, then `FileNode/set` update with `blobId` and `expectedBlobId` = base version | base version; R1 |
| `modifyItem`, rename or move | `FileNode/set` update `name` or `parentId` | `ifInState` is not used; last writer wins (R5) |
| `deleteItem` | `FileNode/set` update `parentId` to the root's `.Trash`, `expectedBlobId` for files | R3 |
| delete from Trash ("Delete Immediately") | `FileNode/set` destroy with `expectedBlobId` (after server chunk `native-conditional-destroy`); folders destroy only when empty or after the server reports `nodeHasChildren` and the client destroys children first | R3 |
| restore from Trash | `FileNode/set` update `parentId` to the original parent, else the root | name collision R4 |

`onExists: "replace"` is never used: it destroys the target node and its shares.

All writes are idempotent from the client's side. A request that timed out is retried with the same arguments; `attachInProgress` and `acceptedParts` make chunked upload safe to repeat. A `create` that may have succeeded is re-checked with `FileNode/get` by name in the parent before it is sent again.

### Conflict rules

Naming of a conflict copy: `<name> (conflict <device name> <yyyy-MM-dd HH.mm>).<ext>`, placed in the same folder as the original. The device name is the label chosen at sign-in.

| Rule | Situation | Result |
|------|-----------|--------|
| R1 | Local content edit; server `blobId` differs from the base version | The server version stays. The local bytes are uploaded as a new file with the conflict name. The original item is then refreshed so the local folder shows the server version (the spike left the local text in place; fixing that is part of chunk `provider-write-path`). A `conflict_log` row and a notification tell the person. |
| R2 | Local edit of a node the server destroyed or moved out of sight | The local bytes are uploaded as a new file in the old parent when it still exists, else in the root's `Recovered` folder (created on demand, never auto-deleted). Not an error to the person beyond one notification. |
| R3 | Local delete; the server version changed since the user last saw it | The delete is not applied. The item stays or returns with the server version, and a notification says "not deleted: changed elsewhere". For a folder, the delete is a move to Trash and is recoverable; the contents travel with it. |
| R4 | Create where the name exists | Same content hash as the existing node: adopt it, no copy. Different content: conflict copy by the naming above. Folders: same name merges into the existing folder (adopt it). |
| R5 | Rename or move races a remote rename or move of the same node | Last writer wins on `parentId` and `name`. No bytes at risk. The result is visible after the next pull. |
| R6 | Write to a node whose rights became read-only (`forbidden`) | The local bytes are saved under the conflict name in Personal's `Recovered` folder when it is writable, and the item is marked read-only locally. The person is told. If nothing is writable, the item stays dirty on disk and shows in "needs attention". |
| R7 | Write into a folder that no longer exists | As R2: the new file goes to the nearest surviving ancestor, else `Recovered`. |
| R8 | Remote edit of a file that is materialized and not dirty | Not a conflict: the new version is announced; the system refetches when the file is opened, or at once under a keep-downloaded rule. |
| R9 | Two local edits queued while offline | The system coalesces them; the extension sees one `modifyItem` with the latest content and the original base version. |
| R10 | Version check fails and the node's hash is pending | Retry with backoff; after the bound, it shows in "needs attention" (not a conflict copy, because nothing diverged). |

Folder deletes are never "merge deletes": a folder the user deleted is moved with everything in it, including files added by others in the meantime. That is recoverable from Trash and is the documented behaviour.

Invariant behind R1 to R7: the number of distinct local contents the person has written and the server has not seen is never greater after the operation than before, unless the person discarded them.

### Offline behaviour

- **Reading offline**: materialized items open. Other items fail with `serverUnreachable`; Finder shows the cloud icon.
- **Writing offline**: edits to materialized files and new files in folders that were listed before are kept dirty by the system and uploaded when the server is reachable. In a folder that was never opened online, creating a file times out (spike finding: the system cannot coordinate a write into a folder it cannot enumerate). That is a system limit; the app documents it.
- **Back online**: the host app's reachability monitor calls `signalErrorResolved(.serverUnreachable)` for each domain, and signals the working set. Pending work resumes by itself (confirmed for `notAuthenticated` in the spike; reachability resume is a verification item).
- **Dirty work and sign-out** are handled in [Sign-in and sign-out](#sign-in-and-sign-out).

### Delete, Trash and restore

- Finder's "Move to Trash" becomes a move into the root's `.Trash`. Nothing is destroyed. That is also what the web app does.
- Destroy happens only from Trash ("Delete Immediately", empty Trash), with `expectedBlobId` once the server accepts it. Until then the client sends a version-checked update first and refuses to destroy a node whose version it has not just read.
- For the owner, destroy is permanent (hard delete). The confirm text is the system's; the extension never destroys on its own initiative.
- Team files: the server moves them into the owner's `.Trash` today, which for a Team file is unverified (V9). Until verified, Team roots are read-write for create and modify, and delete of a Team file is allowed only after V9 passes.
- A remote trash or destroy of a materialized, clean file removes it from the folder. A remote trash of a dirty file is rule R2.

### Traffic

The host runs a per-IP firewall that bans above about 60 requests a minute (2026-11-19). A Mac with a browser tab, a phone, and several File Provider domains shares one IP. The client is built against that budget.

- **One pacer per device** in the core (`TrafficGovernor`). Every request from the host and from every extension goes through it. Extensions are separate processes, so the pacer's state (next slot, backoff, budget numbers) lives in a small file in the app group container with a file lock. The same rule as the web governor: background reads may wait; writes and requests a person is waiting for (an open file, a save) are not delayed beyond the burst limit and never reordered.
- **Budget numbers come from the server**: the client reads `X-WGW-Traffic-Budget` (`background`, `bulk`, `burst`) on every response. When the header is absent it assumes the `shared` profile (30, 20, 10 per minute). `0` means unpaced.
- **Doorbell** (the JMAP event source poll, `GET .../jmap/events/FileNode/...`): one loop per domain, sent with a device id of its own (`X-WGW-Browser-Id` equivalent) so the push limiter does not put it in the shared bucket. Cadence tiers per domain: **active** 6 s for two minutes after a local file operation or a ring; **idle** 15 s; **background** 60 s (Low Power Mode, battery below 20 percent, screen locked, or no user input). With several domains the sum is capped: above three domains the idle and background intervals stretch in proportion. These are starting values (D4). **The server decides the budget and the client clamps to it**: a longer interval announced by the server always wins over the numbers here, and the client never polls faster than announced.
- **Many devices behind one IP.** The starting values alone do not fit an office. Fifteen Macs with two domains each are 30 doorbell loops: 120 requests a minute when idle (15 s), 300 when active (6 s), 30 in the background (60 s), against a firewall limit of about 60. A client cannot see its neighbours, so the server has to announce a longer interval when many native devices share an IP. Chunk `native-traffic-profile` adds that announcement and tests this scenario. Browsers on the same IP come on top; `2284-traffic-budget` already says an office needs the host to whitelist its IP, and that stays true.
- **Pull on open**: when the system asks to enumerate a folder, the extension does one coalesced pull (at most once per 3 s per domain). Freshness for a person looking at a folder does not depend on the idle cadence.
- **Wake and resume**: after sleep or network change, one pull per domain, jittered over 5 s (longer when the server announces it), before the doorbell resumes. No thundering herd of several Macs at 08:00.
- **Rings carry no data**: a ring is "pull now". One `FileNode/changes` and at most a few `FileNode/get` calls follow.
- **Backoff**: `429` or `503` stops background work for the `Retry-After` value, capped at 5 minutes, shared by all domains on the same host address. Network errors back off exponentially with jitter, capped at 5 minutes. The backoff state is shared across processes through the same file.
- **Transfers**: downloads are one ranged `GET` per file (cheap in requests). Uploads cost one request per part plus finish and set. Part size and concurrency come from the session (`maxSizeUpload`, `maxConcurrentUpload`, `stepBudgetBytes`), never constants. A 1 GB file in 8 MiB parts is over 128 requests; the pacer's `bulk` lane spreads them, and progress is reported through `NSProgress`.
- **Self-ring**: handled by the `newState` rule above, no server change needed.

### Errors and recovery

| Signal | Client behaviour |
|--------|------------------|
| `401`, expired access token | Refresh once (single-flight, see below), retry. If refresh fails with an invalid grant: `notAuthenticated`. |
| Refresh token revoked on the server (device removed) | Extension answers `notAuthenticated` for every call. The host shows "Sign in needed" and a notification. After sign-in, `signalErrorResolved(.notAuthenticated)` plus a working-set signal: waiting work goes up by itself (confirmed in the spike). |
| `403` for an item | R6. |
| `404` or node gone | The item is removed from the store; dirty content R2. |
| `versionMismatch` | R1 or R10. |
| `alreadyExists` | R4. |
| `507`, `overQuota`, `413` | `.insufficientQuota`. Items stay dirty. Notification once per hour per domain. Retry on the next ring and when the person frees space. |
| `429`, `503` | Backoff above. |
| Network down, DNS, TLS failure | `.serverUnreachable`; resume on reachability. A certificate error is never bypassed; it shows as a sign-in-level problem ("cannot verify this server"). |
| Server negotiates TLS 1.2 | Not an error. Sync runs; the workspace shows the TLS warning (D9). |
| Server offers nothing newer than TLS 1.1 | Sign-in-level problem, like a certificate error: "This server's encryption is too old. Ask its administrator to update it." No automatic retry, since waiting does not fix it. Checked first in workspace discovery, before the sign-in page (V22). Work stays dirty and waits. The workspace offers Try again; on success the client resolves the error, signals the working set and waiting work goes up. Which error the extension returns to the system for this case is settled in V22. |
| `cannotCalculateChanges` | Reconcile. |
| Paused by the person | No network calls. Work stays dirty and waits; see [Pause syncing](#pause-syncing). |
| Extension killed during an upload | The next call resumes from `upload_session` (`nextIndex`, part hashes) or re-uploads. The final attach is repeated until `attachInProgress` clears. |
| Local store corrupt or schema newer than the code | Drop and rebuild (principle 2). The system's dirty tracking is untouched. |
| Server contract newer than the client supports | The domain keeps working read-only if possible and shows "Update the app". It never writes with an API it does not know. |

**Single-flight refresh across processes.** Refresh tokens rotate (verified in the spike). Two processes refreshing the same token at once would invalidate the login. The core takes a cross-process lock (a file lock in the app group container) around "read refresh token from Keychain, refresh, write the new token". After the lock, a process re-reads the Keychain and skips the refresh if another process already did it.

## Sign-in and sign-out

### Sign-in

- The app opens the workspace's own login page in `ASWebAuthenticationSession`. Two-step verification, passkeys and single sign-on work because the page is the same page the web app uses. The session is non-ephemeral by default (passkeys and password managers work); a "shared device" choice makes it ephemeral.
- The result is a one-time code in a callback URL (custom scheme owned by the app). The app exchanges it, with PKCE, for an access token and a refresh token (server chunk `native-auth-token`). The refresh token comes in the response body and carries a device label (default: the Mac's name, editable), so it is listed in the person's settings and can be revoked per device. The spike read the refresh token from a cookie header; that workaround goes away.
- The server already uses Laravel Passport tokens (`packages/api/app/Services/Auth/UserSessionRevoker.php:46`); the authorization-code grant with PKCE is a Passport feature. Whether the existing token model can carry a device label and be listed and revoked per device is verified first in chunk `native-auth-token`. If it cannot, the fallback is a purpose-built device-token endpoint with the same client contract.
- **Where the token lives**: the refresh token in the Keychain, in a keychain access group shared by app and extension (`kSecAttrAccessibleAfterFirstUnlock`, not synchronizable, data protection keychain). The access token stays in memory per process (lifetime 3600 s). Nothing secret is written to the app group container or to logs. A real build needs an Apple Developer identity for the access group and app group entitlements; the spike ran ad-hoc signed with a JSON file instead.
- **Workspace discovery**: the person types a workspace address. The app fetches a small public document (name, API contract version, login and token endpoints, minimum client version; server chunk `native-discovery`) before opening the login page, so a wrong address or an old server fails before sign-in.
- A domain identifier is `<workspace host>|<account id>`; the display name is the workspace name, plus the account name when the same workspace is added twice.

### Sign-out

Unsent changes always lead to a question (D6). Nothing is thrown away unless the person picks Discard.

1. The app counts the unsent changes in the domain and shows the number, like the web app's prompt in #2642: "3 files have changes that are not uploaded yet." The count comes from the system's pending-items enumerator (V21). With no unsent changes there is no question about files.
2. The person chooses:
   - **Upload first**: the app uploads what is waiting, shows progress, and signs out when nothing is left. If an upload fails, the network drops, or the person stops it, the domain stays signed in and the question returns with the new count. On a paused domain this choice resumes syncing first. When the server has already revoked the login, this choice needs a new sign-in first.
   - **Keep a copy**: the unsent files stay in a normal folder on the Mac, and the app says where.
   - **Discard**: asks once more, naming the number of files, then removes them.
   - **Cancel**.
3. Preselected: **Keep a copy** on an own device; **Upload first** on a shared device. On a shared device, Keep a copy shows a warning: the copy stays behind and the next person who uses this macOS account can read it.
4. The app counts again just before removal, because a file can be saved while the dialog is open. New unsent changes bring the question back.
5. The app removes the domain: `removeDomain(domain, mode: .preserveDirtyUserData)` for Upload first and Keep a copy, so a late save still survives; `.removeAll` only after Discard.
6. When the system kept something, the app shows the folder it returned (`~/Library/CloudStorage/<name> (<date time>)`, confirmed in the spike) with a "Show in Finder" button. Only unsent files are there, with their parent path; clean files are not (spike finding).
7. The app revokes the device token on the server and deletes the Keychain items. Offline, the Keychain items are still deleted, and the app says that the device stays listed in the person's settings until they remove it there.

**Shared device profile** (the `shared` profile of #2642): no automatic downloading, and sign-out removes everything on disk except a copy the person chose to keep.

**Difference from #2642**: the web app signs out of a shared profile without a prompt, because its `off` mode never holds unsent work. A folder in Finder cannot refuse a save while offline, so unsent files can exist on a shared Mac, and the native client asks.

### Signed out by the server

An invalid token makes the extension answer `notAuthenticated`. Finder shows reads as failing; what Finder shows beyond that is unverified (V2). The host app shows the domain as "Sign in needed", posts one notification, and opens the sign-in session on click. After a successful sign-in with the same account, the same domain continues (no re-add). A different account on the same domain is refused: remove and add instead.

## Several workspaces at once

- One domain per workspace and account (confirmed: one extension process per domain, separate state, separate login).
- **Accounts screen** (the app's main window and the Settings pane): a list with workspace name, account, status, space used on the server (JMAP quota), and Sign out. A button "Add workspace".
- **Status** per domain, one of: Up to date, Syncing (n items), Paused by you, Offline, Sign in needed, Over quota, Needs attention (n), Switch off in System Settings.
- **Saving power** is not a separate status. Low Power Mode, a low battery or a locked screen only slow the doorbell to the background tier; uploads and downloads go on. The menu shows "Checking less often to save power" under the normal status.
- **"Needs attention"** lists conflict copies made, items that failed more than the retry bound, and read-only rejections, each with "Show in Finder".
- **Add workspace**: address, then the web sign-in, then the offline profile question (first domain on this Mac only: "my own Mac" or "shared Mac"), then a screen about the system switch (below), then "Open in Finder".
- **The system switch.** In the spike, every new domain was off until the person turned it on in System Settings, General, Login Items and Extensions, File Providers; while off, opening the folder blocked until a timeout, and the extension got no calls. Removing and re-adding a domain turned it off again. The app cannot turn it on. So onboarding must: explain the step in words and with a picture, offer a button that opens that pane, and detect when it is on to move forward. Detection is itself unverified (V1): `userEnabled` reported true while the switch was off. Candidate: a timed probe that lists the domain's folder from a background thread and treats a timeout as "off", combined with the extension writing a "first call received" marker in the app group container.
  - **Open (O1): per domain or per app?** Outcome A, per domain: every "Add workspace" ends with the switch screen, and the screen is part of the flow, not a one-off. Outcome B, per app or extension: the screen shows only for the first workspace, and later domains skip it once detection says on. The flow above works for both: the screen appears when detection says off. Wouter is checking how Dropbox and OneDrive appear in that pane.
- Finder sidebar name = the domain display name. The icon is the provider app's icon (a per-domain icon is not offered by the framework as far as known; unverified).

## Pause syncing

In v1 on the Mac (D8). A button in the menu bar pauses one workspace or all of them.

**What pausing does**

- The domain's doorbell stops and the pacer sends nothing for that domain: no pulls, uploads or downloads. An upload part already on its way finishes; `upload_session` keeps the progress.
- The folder stays readable from local state: listings come from `node`, and files already on disk open. A file that is not on disk does not download until syncing resumes.
- Local edits, new files, renames and deletes are accepted and stay dirty with the system. Nothing is lost, and no conflict is decided while paused.
- The status shows **Paused by you** with a **Resume** button, and the menu bar icon shows it too. The state is stored per domain in the app group container and survives quitting the app and restarting the Mac. There is no timer: only the person resumes.

**What resuming does**, in this order: clear the paused state, pull the change feed (or reconcile when the state is too old), then let the waiting work go up. Pulling first means every upload is checked against the current server version, so rules R1 to R10 apply as after any offline period. If the login expired during a long pause (the refresh token lasts 14 days by default), resuming leads to "Sign in needed", and the waiting work stays.

**Manual and automatic are separate.** Power saving slows the doorbell and ends by itself. Paused by you stops everything and never ends by itself. When both apply, the status shows Paused by you. Ending Low Power Mode does not resume a paused domain.

**How it is built.** Two routes, chosen by V17:

1. Preferred: the framework's temporary disconnect and reconnect on `NSFileProviderManager`, which would let Finder show the pause itself. From memory, not tested in the spike. V17 checks that it exists and works for this, what Finder shows, and what happens to reads, saves, renames and deletes meanwhile.
2. Fallback: a pause in the client. The host stops the doorbell, and the extension reads the paused state and answers work that needs the network with `.serverUnreachable`, without a network call. On resume the host calls `signalErrorResolved(.serverUnreachable)`. The drawback is that Finder may show waiting items as failed rather than paused; the menu bar explains it.

The rules above hold for both routes. If the disconnect call blocks reading local files or saving, the fallback is used.

## Offline policy

Same words as #2642, set per device and never synced.

| Mode | Behaviour |
|------|-----------|
| **On demand** (`lean`, default) | Files download when opened. The system keeps recent files and may evict the rest under disk pressure. No automatic downloading. |
| **Keep everything** (`full`, optional) | Eligible files are marked `.downloadEagerlyAndKeepDownloaded`. Options: a maximum file size, and an optional storage cap for the whole device. |
| **Shared device** (profile) | `lean`, no automatic downloading, everything removed at sign-out (see above). |

- **Per folder** the control stays Finder's own Keep Downloaded and Remove Download. The extension does not build a second per-folder UI.
- **How `full` is applied**: each item's `contentPolicy` is computed by the extension from the rules: `.downloadEagerlyAndKeepDownloaded` for files up to the maximum size, `.inherited` for the rest. Verified in the spike: per-folder and per-size rules work from macOS 13, but the system schedules the download itself (about a minute on battery), and a changed rule only reaches items the extension announces again. So a rule change bumps `rule_revision`, which changes the metadata version of the affected items, and the extension announces them in batches of 500 through the working set.
- **Storage cap**: eligible files are taken in order of most recent `modified` until the cap is full; the rest stay `.inherited`. When the cap is reached the person sees "Some files stay online-only because of your storage limit."
- **Eviction**: `evictItem` works (verified). A keep-downloaded item refuses with `NSFileProviderErrorNonEvictable` (-2008), so the policy is respected; the app shows those as "kept".
- **Storage overview** (Settings pane): per domain, space used on the server, space used on this Mac, and the largest materialized items. The materialized list comes from the system's materialized-items enumerator (unverified, V12).
- **Free up space**: evicts every materialized item that is clean and not keep-downloaded, optionally older than a chosen age. It reports count and bytes freed and skips dirty items. It never touches dirty data.
- **iOS**: on demand only; "Keep Downloaded" is the system's own control in the Files app.
- **Open (O2)**: the web Drive has its own "keep offline" list. Is that the same as Keep Downloaded in Finder? If yes, the two could one day be one list per device; if not, the pane labels must keep the two apart. Not needed to build the first slices.

## Server work this spec carries

These belong to the web repo (`packages/api`) and are separate server chunks. Evidence for each is in research/server-check.md.

| Id | Work | Why |
|----|------|-----|
| S1 | **Native sign-in**: authorization code with PKCE, refresh token in the body, device label, list and revoke per device in Settings; the two-factor challenge happens on the web login page. | The refresh token now travels only as an HttpOnly cookie scoped to `/api/v1/auth` (`AuthTokenResource.php`, `RefreshController.php:23`); a native client would share a 14-day credential in a cookie jar with no device name. |
| S2 | **Client modified time**: accept `modified` on `FileNode/set` create and update and store it as the file's mtime. | `modified` is the upload time today; `SUPPORTED_UPDATE_PROPS` lacks it (`FileNodeSetService.php:52`). Finder would show upload times. |
| S3 | **Conditional destroy**: `expectedBlobId` on `destroy`. | Deleting a file another device just changed deletes the new version. |
| S4 | **Paged changes**: honour `maxChanges`, return `hasMoreChanges`, scope the query to the caller's roots. | `hasMoreChanges` is always `false` (`FileNodeChangesMethod.php:66`); a Mac back after a month or a Team join gets one response, and cost follows server-wide writes. |
| S5 | **Native clients in the traffic budget**: a `native` section in the budget document (cadences above), a required device id on the push route, upload pacing from the same numbers, a decision on how a browser, a Mac and a phone share one IP. | `2284-traffic-budget` lists native DAV clients as a non-goal; the push limiter puts a client without a browser id in the shared bucket (`JmapPushRateLimiters.php`). |
| S6 | **Native wake channel: contract only.** The shape is fixed now and built in S10; see [Waking devices](#waking-devices). iOS v1 ships without it and refreshes when the app or the Files picker is open (pull on open). | Nothing in an iOS extension can hold a doorbell connection, and the server has Web Push only. Fixing the shape now keeps the relay from changing the sync model later. |
| S7 | **Workspace discovery** document: name, contract version, auth endpoints, minimum client version. A contract version in the JMAP session so a client can refuse unknown servers. | The client must fail before sign-in on a wrong or too-old address. Whether something like it already exists is checked first. |
| S8 | Optional: a flag on the tree capability that makes `FileNode/changes` and `query` skip dot paths other than `.Trash`. | Every client now filters; low value, no blocker. |
| S9 | Decision: tombstone horizon (30 days) against a laptop shut for a month. Default: keep, because the client falls back to a full reconcile, which is correct. | Cost, not correctness. |

| S10 | **Push relay and wake channel**: a small stateless relay run by WeGotWorkspace B.V. that holds the APNs key, plus the per-device channel on the server. Comes after the Mac core and blocks no v1 chunk. | A self-hosted server cannot send APNs pushes to an app signed by another team. |

Also on the server, no change needed but fixed here so nobody trips on it: "delete" is a move to `.Trash` (destroy is permanent for the owner), `onExists: "replace"` is never used, the feed contains hidden folders, locks do not exist over JMAP, and Team display names must be available to the client (V10 checks whether the root node's `name` is the slug).

### Waking devices

Direction (D3): a company push relay over APNs. Nextcloud's push proxy and Matrix's push gateway solve the same problem the same way (from memory).

**A wake is a hint without content.** It says "pull now" and nothing else. The client always gets the truth from the change feed, so a lost, late, doubled or forged wake can cost a request but never correctness.

**The channel (S6, fixed now).** Next to Web Push, the server keeps a per-device "native wake" record, tied to the device from S1 and deleted when that device is revoked:

| Field | Meaning |
|-------|---------|
| type | Which kind of wake: `apns-app` or `apns-fileprovider`. Room for others. |
| device token | The address to wake. The server treats it as opaque. |
| secret | Random, made by the app for this one server and device pair. |

The app registers itself, with the relay and with its own server. Only a pair the app registered can send a wake.

**The relay (S10).**

- **Stateless, yet only registered pairs.** Those two only fit together if the registration travels with the request. Proposal: when the app registers, the relay returns a sealed handle holding the device token, the type, an expiry and a hash of the secret, encrypted with the relay's own key. The app gives its server the handle (as the "device token" above) and the secret. The server sends both; the relay opens the handle, checks the secret and calls APNs. There is no database, and the server never sees the raw token.
- **Abuse limits**: a rate limit per handle and per sending address, kept in memory; handles expire and the app renews them; anything that is not exactly a handle and a secret is refused.
- **No content**: no names, paths, account or workspace address in the payload or in relay logs. The relay does see the sending server's IP address and the timing; the docs say so.
- **Self-hosters can turn it off** with one server setting. Then no wake is ever sent.
- **When it is off or down**, the client falls back to pull on open, and on the Mac to the doorbell.

**On the Mac** the relay could make the doorbell poll a safety net at, for example, 60 s, which would also ease the many-devices problem above. That depends on V20.

## Repo and licence

### Separate repository

The client lives in its own repository, `files-client`, in the same organisation (D2): its own Xcode project, macOS CI, notarisation and release rhythm. The web monorepo is a pnpm and Composer workspace and has no Xcode build; a Swift CI there would slow every web PR and a client release would be tied to server releases.

Layout. The repo holds the Files client only; another native client gets its own repository.

```text
files-client/
  Package.swift                 Swift Package: WGWCore, WGWSync, WGWFileProviderKit
  Sources/WGWCore/              API client, auth protocol, models, traffic governor (no Apple-only API)
  Sources/WGWSync/              local store, reconcile, change log, conflict rules, offline rules
  Sources/WGWFileProviderKit/   shared File Provider code (macOS and iOS)
  Tests/                        unit, model-based and contract tests
  App/                          Xcode project
    Mac/                        menu bar app
    iOS/                        iOS app
    Extension/                  File Provider extension targets
  contract/                     pinned server contract version, local stack scripts
  docs/  AGENTS.md  CLAUDE.md  .agents/  LICENSE  CONTRIBUTING.md  THIRD_PARTY_NOTICES.md
```

`WGWCore` and `WGWSync` must build and test on Linux as well, so contract tests can run on a plain Linux CI runner with the server in Docker. (macOS CI runners do not offer Docker; a macOS job can instead start the same SQLite stack the spike used with PHP's built-in server.)

### Contract with the server

- The server publishes a **contract version** (S7) and the list of JMAP capability URIs the client relies on (`filenode-tree`, `filenode-version-check`, `blob-assembly`, quota, the new native-auth endpoints). The client declares the range it supports and refuses outside it (see Errors).
- The client repo's CI runs a **contract suite** against a pinned server release on a local stack (never a hosted instance). The web repo adds the mirror test: a server change that breaks a call the client uses fails there first.
- Breaking changes go through a contract version bump with one previous version still accepted, because a Mac app in the field updates later than a server.
- The spike's own e2e stack (SQLite, `php -S`, fixed ports) is the template; it must run from the same checkout as the API it tests and one suite at a time.
- **TLS 1.3 preferred, TLS 1.2 accepted with a warning (D9).** The hosted server accepts TLS 1.3 only since 2026-12-22 (saas-infra#36), so clients that offer the hybrid post-quantum key exchange X25519MLKEM768 get it. The client uses the system's TLS through `URLSession` and sets `tlsMinimumSupportedProtocolVersion` to TLS 1.2 explicitly wherever the platform has it: App Transport Security already refuses less on Apple systems, but the Linux build of `WGWCore` has no such guard. TLS 1.2 stays allowed because a self-hosted server on shared hosting gets its TLS version from the hosting company, and its owner often cannot change it. When a workspace's connection negotiates less than TLS 1.3 (`negotiatedTLSProtocolVersion` in the task metrics), the workspace shows a lasting warning, not an error: "This server uses TLS 1.2. The connection is encrypted, but with an older version. Ask its administrator to turn on TLS 1.3." Sync keeps working. The warning is about the TLS version only and promises no post-quantum protection: TLS 1.3 gets that only when both the server and the operating system support X25519MLKEM768, so a Mac before macOS 26 has none and shows no warning. Another native client in its own repository (D2) brings its own TLS 1.3 stack, such as rustls, Go or OpenSSL 3.5, wherever the system's TLS has none; Windows 10's Schannel lacks it.

### Licence

Facts from this repository: `LICENSE` is AGPL-3.0-or-later, copyright WeGotWorkspace B.V.; `COMMERCIAL-LICENSE.md` says "AGPL is the only license" and that no proprietary or OEM licence is sold; `CONTRIBUTING.md` says there is no CLA and contributions are inbound equals outbound under AGPL-3.0-or-later.

Direction (D1): the client is **AGPL-3.0-or-later with an App Store exception**, written as an additional permission under section 7 of the AGPL. Contributions come in under a DCO sign-off; there is no CLA. This section records choices and conditions. It is not legal advice, and what is uncertain is marked.

**Why the exception is there from the first commit.** iOS apps reach people through the App Store, and GPL-family licences have a history of friction with its terms (the case usually cited is a GPL media player removed in 2011 after a contributor complained; from memory, unverified). A copyright holder can grant extra permission for its own code only. If contributors submit under a licence text that already has the exception, their code carries it too; added later, it needs each contributor's agreement.

**Conditions until the legal review is done**

1. `CONTRIBUTING.md` says that outside code contributions are not accepted for now.
2. The exception is in `LICENSE` from the start, in any case before the first release and before the first outside contribution.
3. Every new dependency gets a licence check. MIT, Apache-2.0, BSD and ISC are fine; third-party GPL or AGPL code is not allowed, because our exception cannot cover code we do not own. Anything else (MPL, LGPL) is looked at case by case.
4. A lawyer reviews the text of the exception before the App Store submission.

**Uncertain, for the lawyer**: whether the wording is enough for the App Store terms as they stand; whether a DCO sign-off under a licence text with an exception is enough to carry that exception; and whether the exception also needs to cover TestFlight.

**Code from the web repo**: its outside contributions came in under plain AGPL, without this exception. Copy code into `files-client` only when WeGotWorkspace B.V. holds all the copyright in it. The spike code was written for this client.

**Point of attention**: this differs from the web repo, which says "AGPL is the only license" and takes contributions under plain AGPL ("no CLA" holds in both). Those documents are not changed by this spec.

**The Mac is not blocked**: it ships outside the App Store with Developer ID and notarisation, where no licence problem is known. Sparkle is the direction for updates (D7). Its licence notices and those of the components it bundles have not been read yet; that happens in `mac-distribution` before it is used, and it must be AGPL-compatible and pass condition 3.

**No analytics or crash-reporting SDKs** by default (privacy, and each brings its own licence).

### Agents and skills for the new repo

Chunk `agent-guardrails` put these in place before any product code. Rules for agents are in [AGENTS.md](../../../AGENTS.md), what a person decides is in [human-gates.md](../../../docs/human-gates.md), and CI is in [ci-and-repo-settings.md](../../../docs/ci-and-repo-settings.md). Eleven skills live in `.agents/skills/`. Nine are rewritten for Swift after the web repo's example: `developer`, `plan-feature`, `git-workflow`, `code-review`, `security`, `clean-code`, `testing`, `verify-issue`, `document`. Two are new: `swift-client` (this sync model as rules) and `file-provider` (what the spike taught). `scripts/done-gate.sh` runs the checks, locally and in CI, and `.agents/invariants.json` ties each invariant in the plan to its test. There is no accessibility or SwiftUI skill yet; write one when the first UI chunk starts.

Skills from the [Swift-Agent-Skills](https://github.com/twostraws/Swift-Agent-Skills) list were read and assessed in [third-party-skills.md](../../../docs/third-party-skills.md). None is installed; the maintainer decides.

## Testing approach

1. **Pure logic first.** Conflict rules R1 to R10, reconcile, change-log and anchor handling, offline rules and the pacer are plain Swift with no framework. Table-driven tests per rule, plus a **model-based test**: a fake server and random interleavings of local edits, remote edits, deletes, moves, offline periods and restarts, asserting the principle "no local bytes are lost" and that both sides converge.
2. **Contract tests** of `WGWCore` against a real local stack (the spike's own e2e stack), covering every call in the operations table, paging, `cannotCalculateChanges`, version mismatch, upload resume, hash pending, quota errors.
3. **File Provider tests on a real mount**, scripted from a shell like the spike (`cp`, `mv`, `ls -lO` for `dataless`, `fileproviderctl dump`, a second actor through the API) in a signed-in test domain. Apple also offers a conformance checker and a testing-operations API for File Provider (from memory: `fileproviderctl check` and `NSFileProviderManager` testing operations; to be confirmed and used if they exist).
4. **Real Finder checks** a person must do, because automation could not click Finder in the spike: context menu Keep Downloaded and Remove Download, what Finder shows when signed out, the onboarding switch, notarised install. These are a written checklist in the repo, run by Wouter.
5. **Many devices behind one IP** (in `native-traffic-profile`): a simulated office of 15 Macs with two domains each, 30 doorbell loops from one IP, against a local server with the `shared` profile. It runs all idle, some active, and all waking within the same minute. Pass: the server log shows at most 60 requests in any minute from that IP, everything counted, and a remote change still arrives everywhere.
6. **Cold start**: every sync test also runs on a fresh domain with an empty store, as the web side learned from cold browsers.
7. **iOS** needs a real iPhone: the simulator cannot subscribe to push and cannot run a File Provider the way a device does for background limits. Only the core runs in CI for iOS (compile and unit tests).
8. **TLS versions**: contract tests also run through a local TLS front that offers only TLS 1.2, and one that offers only TLS 1.1 (V22). Recent OpenSSL refuses TLS 1.1 by default, so that front needs its own configuration (for example `MinProtocol = TLSv1.1` and `@SECLEVEL=0` in its cipher string).
9. **Run a test script before handing it over**: its author runs each step first.

## Verification points (not blocked on; to be proven in the named chunk)

| Id | Point | Chunk |
|----|-------|-------|
| V1 | Detecting that the system switch is off or on; whether the switch is per domain or per app (O1). | `app-menubar-and-accounts` |
| V2 | What Finder shows when a domain is `notAuthenticated` (banner, badge, sign-in prompt) and the Finder context menu Keep Downloaded and Remove Download. | `app-sign-in-out` |
| V3 | Behaviour on low disk space: eviction under pressure, errors when a download does not fit. | `scale-and-resilience` |
| V4 | Files above 1 GB (parts, pacing, memory, progress, resume after a kill). | `scale-and-resilience` |
| V5 | Thousands of files: enumeration paging in the extension, store size, first reconcile time and request count. | `scale-and-resilience` |
| V6 | Sleep and wake, network change, and a second Mac as a second actor. | `scale-and-resilience` |
| V7 | Rename during upload (the spike only proved the final-name case). | `provider-write-path` |
| V8 | Conflict display: after R1 the local folder must show the server version (spike: it kept the local text for 40 s and more). | `provider-write-path` |
| V9 | Team roots with Trash: which `.Trash` receives a deleted Team file, and restore. | `team-roots-and-trash` |
| V10 | Team display names: is the root node's `name` the slug or a display name. | `team-roots-and-trash` |
| V11 | Extension upgrade while a domain is mounted; permanent delete from Trash ("Delete Immediately"). | `scale-and-resilience` |
| V12 | The materialized-items enumerator for the storage overview and Free up space. | `offline-policy-and-storage` |
| V13 | iOS: extension memory limit, background time, Files app behaviour, wake-ups. Real iPhone only. | `ios-shell` |
| V14 | Notarisation, Developer ID signing with hardened runtime, keychain access group and app group in a real build. | `mac-distribution` |
| V15 | Reachability resume after offline (`signalErrorResolved(.serverUnreachable)`). | `provider-write-path` |
| V16 | Policy rule change: do items re-announced through the working set actually change their `contentPolicy` in the system, and how a Finder-set Keep Downloaded interacts with the extension's own `contentPolicy`. | `offline-policy-and-storage` |
| V17 | Pause: does the framework's temporary disconnect and reconnect work for this, what does Finder show, and what happens to reads, saves, renames and deletes while paused. Decides between the two routes in Pause syncing. | `app-pause-sync` |
| V18 | A synthetic item that comes and goes: can "Shared with me" be left out while there are no shares, then appear and disappear without a re-enumeration of the domain. | `provider-read-only` |
| V19 | The PushKit file-provider push type, which should wake the extension directly (from memory; not tested in the spike). | `native-wake-relay` |
| V20 | Whether APNs works for a Mac app distributed outside the App Store. If it does, the Mac doorbell can become a 60 s safety net. | `native-wake-relay` |
| V21 | Counting unsent changes through the system's pending-items enumerator (from memory; not tested in the spike). | `app-sign-in-out` |
| V22 | From which macOS and iOS versions `URLSession` negotiates X25519MLKEM768 with our server (reported on by default from macOS 26 and iOS 26; older versions get TLS 1.3 without it). Whether `negotiatedTLSProtocolVersion` is filled on every target, including the Linux build of `WGWCore`. Whether a server with nothing newer than TLS 1.1 gives an error the client can tell apart from other network failures, and which `NSFileProviderError` the extension returns to the system for it. Needs a test server that offers only TLS 1.2 and one that offers only TLS 1.1, since the local stack runs `php -S` without TLS. | `core-jmap-client`, `app-sign-in-out` |

## Decisions (2026-12-15)

Taken by Wouter on 2026-12-15.

| Id | Decision |
|----|----------|
| D1 | AGPL-3.0-or-later plus an App Store exception as an additional permission (AGPL section 7), DCO, no CLA. The exception is in `LICENSE` from the start. No outside code contributions until a lawyer has reviewed the text, which happens before the App Store submission. The Mac is not blocked. |
| D2 | The repository is `files-client`, in the same organisation. Other native clients get their own repository. |
| D3 | A company push relay (APNs) is the direction. iOS v1 ships without it and pulls on open. The wake channel is fixed now (S6); the relay is its own server chunk after the Mac core (S10). |
| D4 | Cadence 6, 15 and 60 s and the cap above three domains are starting values. The server decides the budget and the client clamps to it. |
| D5 | "Shared with me", `Recovered` and the conflict name as written. "Shared with me" shows only when there is at least one personal share. |
| D6 | Sign-out with unsent files always asks: upload first, keep a copy, or discard. Preselected: keep a copy on an own device, upload first on a shared one. |
| D7 | Sparkle is the direction for Mac updates, after its licence notices have been read. |
| D8 | A manual "Pause syncing" is in v1 on the Mac. |
| D9 | (2026-12-22) The client accepts TLS 1.2 from a self-hosted server and shows a lasting warning; it does not refuse it. Self-hosters on shared hosting cannot choose their TLS version. |

Still open, not blocking:

- **O1**: is the System Settings switch per domain or per app? Wouter looks at how Dropbox and OneDrive appear there.
- **O2**: is the web Drive's "keep offline" list the same as Keep Downloaded in Finder?

## Edge cases

- Same file edited on two Macs offline: the first to reach the server wins; the second gets R1.
- A Team the person leaves while files are materialized: the nodes arrive as `destroyed` after a reconcile; clean files disappear, dirty ones follow R2.
- A file renamed to a name starting with a dot: it is hidden by the client filter only if the dot is in a folder segment; a dot file at the end of a visible path is a normal file. (Verified against the filter rule in chunk `core-store-reconcile`.)
- A node shared with the person is also inside a Team they belong to: it appears once, under the Team; the share root is dropped when its path is under a visible root.
- A workspace address that changes (moved host): the domain's address is editable only by signing in again; tokens never move between hosts.
- Case-insensitive volume against a case-sensitive server: two nodes whose names differ only by case in one folder. The second is shown as `name (case conflict)` locally and the person is told; the server names are not changed. (To verify in chunk `provider-read-only`.)
- Names with characters Finder cannot show (a slash, a colon): the server name is kept and the local name is escaped; the mapping is stored so a rename round trip does not rename the server node.
- A very large folder listing offline: served from `node`, no network.
- Clock skew between Mac and server: mtime comes from the file; the client does not adjust it, and S2 clamps absurd values (future by more than a day) to the upload time.
- The last share is withdrawn while a file under "Shared with me" has unsent changes: rule R2 saves the content in Personal's `Recovered` folder, then the folder disappears.
- The person signs out of a paused workspace: the unsent question is the same; Upload first resumes syncing.
- Paused for longer than the tombstone horizon: resuming starts with a reconcile.
