Source: ad-hoc

# Files client spike, step 1: does the Drive server have what a sync client needs?

Spike notes, not a spec. Question: can a native macOS (later iOS) Files client, built as a File Provider extension in Swift, run on the Drive server as it is, and what must the server gain first?

Read against `origin/main` at `6a6a8810a` (2026-12-15). Paths are under `packages/api/` unless noted. Nothing was run: this is a code and spec read. Server code is unchanged.

## Summary

The Drive server is closer to a sync server than expected. The JMAP FileNode surface (draft-ietf-jmap-filenode, plus WGW extensions) already has stable node ids, a change feed with tombstones, a per-file compare-and-swap write, resumable chunked upload, ranged download and a push doorbell. A client does not need WebDAV, and WebDAV could not do the job anyway (see Q2).

Four things are missing or weak and belong in the spec as server work: native sign-in (refresh token only travels in a cookie), the client's file modification time (cannot be set on update), a paged change feed (`hasMoreChanges` is always false), and a place for native clients in the traffic budget (the budget spec excludes them).

| # | Question | Verdict |
|---|----------|---------|
| 1 | Stable id across rename and move | **Present** |
| 2 | Change feed with deletes and moves | **Present**, no paging, one hidden-path trap |
| 3 | Etags, conditional write, locks, conflicts, history | **Half**: conditional update yes; conditional delete, locks, mtime no |
| 4 | Large files: chunked upload and range download | **Present**, bounded by the request budget |
| 5 | Live updates and the traffic budget | **Half**: a 3 s poll doorbell, no native-client budget |
| 6 | Teams, ACL, sharing, auth for a native client | ACL **present**; native auth **half** |

## 1. Stable ids: present

- Every file and folder has a `node_id` (`Models/JmapFileNode.php:15`, minted in `FileNodeIndexService::mintNodeId`).
- A move or rename keeps the id and rewrites `storage_key`, `name`, `parent_node_id` (and every descendant's key) in `FileNodeIndexService.php:410` (`moveNode`). Descendants keep their ids too.
- Replacing content keeps the id: `FileNode/set` update with a new `blobId` goes through `FileNodeSetService.php:324` (`applyUpdate`), the same node. Renaming and moving are `parentId`/`name` in the same update (`SUPPORTED_UPDATE_PROPS`, `FileNodeSetService.php:52`).
- A DAV MOVE over an existing file used to leave the overwritten node live; main now tombstones it (`FileNodeIndexService.php:428-431`).

Caveats for the client:
- `onExists: "replace"` destroys the target node and its shares (`FileNodeSetService.php:37`). The client should not use it for a normal save; it should update the existing node with `expectedBlobId`.
- A node shared with someone keeps its owner's `parentId`, which the grantee cannot see (`.agents/specs/2063-one-file-tree/spec.md`, "Share roots"). The client must place such roots itself (see Q6).
- Ids are opaque strings, random per node, in no useful order.

## 2. Change feed: present, with two gaps

What exists:
- `FileNode/changes` (`Services/Jmap/Methods/FileNodeChangesMethod.php`) returns `created`, `updated`, `destroyed` id lists since a state, from `FileNodeChangeFeed.php:26`.
- Deletes are tombstones (`deleted_at`, `FileNodeChangeFeed.php:45-50`). Moves out of the caller's view come back as `destroyed`, moves into it as `updated` including every descendant of a moved folder (`FileNodeDepartures::movedSince`, `FileNodeDepartures.php:55`; `FileNodeChangeFeed.php:57-64`).
- State is `<token>.<scopeHash>` (`FileNodeSyncState.php:63`, `:129`). The token is the global sequence, encrypted per user. The scope hash covers the roots (own tree plus member Teams) and live grants. A Team join or leave, or a grant change, answers `cannotCalculateChanges`, and so does a state older than the tombstone horizon (default 30 days: `FileNodeReindexer.php:43`, `FileNodeIndexService.php:673`).
- Whole-tree enumeration: keyset paging by `node_id` pinned to a state (`asOfState`, `idAfter`, capability `https://wegotworkspace.org/jmap/filenode-tree`; `FileNodeQueryMethod.php`, `FileNodeTreeScope.php`). The web app's first sync of 20k nodes takes about 3 listing requests. Per-folder listing also works (`filter.parentId`, `FileNodeQueryMethod.php:33`), with position paging and `canCalculateChanges: false`.
- `FileNode/get` takes 500 ids per call (`MAX_OBJECTS_IN_GET`, `Services/Jmap/JmapCapabilities.php`), up to 32 calls per request.
- Node properties a client needs are there: `id`, `parentId`, `nodeType`, `blobId`, `size`, `name`, `created`, `modified`, `myRights`, `path` (with the tree capability) (`FileNodeMapper.php:117-148`).

Gaps:
- **No paging of changes.** `hasMoreChanges` is always `false` and `maxChanges` is validated and ignored (`FileNodeChangesMethod.php:66`, `Methods/Concerns/ValidatesChangesArguments.php:26`). A client back after a long absence, or after a Team join, gets one response. The query behind it loads every row with a higher sequence for the whole server and filters to the caller afterwards (`FileNodeChangeFeed.php:32-41`), so cost follows server-wide write volume, which `docs/architecture/jmap-push.md` already names as the reason push uses markers.
- **Hidden paths come through the feed.** `isVisibleKey` (`FileNodeVisibility.php:51`) checks roots and archived Projects only; `.notes` and `.attachments` rows are in `created`/`updated`. The web client drops them (`2063` spec, "Dot paths"). A native client must drop every node whose `path` has a dot segment other than `.Trash`, or the user sees internal folders.
- `updated` does not say what changed (rename, content, rights). The client gets the node and diffs.
- The feed only names ids; the client always follows with `FileNode/get`.

Not an option: WebDAV. `/files` is served by Sabre, but `FlysystemDirectory` is a plain `ICollection` (`Dav/Storage/FlysystemDirectory.php:12`), so there is no `sync-collection` report for files, and no file id property. The `Sync` plugin is registered (`Dav/SabreServerFactory.php:133`) but only serves calendars and address books. Treat DAV as a fallback for other tools, not as the base.

## 3. Versions, conditional writes, locks, conflicts: half

Present:
- **Version token** is the `blobId`: `fnb-<nodeId>-<first 8 hex of sha256>`, changing with content (`FileNodeMapper.php:174`). While the true hash is pending (files written outside WGW) it is a provisional size+mtime value.
- **Conditional update.** `FileNode/set` update with `expectedBlobId`, behind capability `https://wegotworkspace.org/jmap/filenode-version-check` (`FileNodeSetService.php:347-348`, `FileNodeVersionCheck.php:49`). A mismatch is a per-object `versionMismatch` with `existingId` and `existingBlobId`. The write is a compare-and-swap claim, so of two writers with the same `expectedBlobId` one wins (`FileNodeVersionCheck.php:72`). The check runs before anything changes (spec `1500-chunked-upload-api`, "Version check").
- **Account-wide guard.** `ifInState` on `FileNode/set` (`FileNodeSetMethod.php`).
- **Create over an existing name.** Default (no `onExists`) answers `alreadyExists`; `rename` makes `name 2`, `name 3` (`FileNodeSetService.php:628-665`). A conflict copy is therefore easy to create.
- **Version history (Epic #2399).** Every write that is not a collab save (WebDAV PUT, JMAP `FileNode/set`, MCP) seals the previous content first (`FileNodeIndexService.php:534` `recordBeforeContentWrite`; spec `2399-version-history`, "Recording"). A native client's saves are therefore covered, for text files. REST at `files/versions*`.
- **Collab documents.** Text files that Docs edits live get an "outside write" path (Yjs rebuild or a prompt for the open editor). A native save on such a file while someone has it open does not lose their text, but they get a quiet takeover or one question.

Missing or weak:
- **Conditional destroy.** `destroy` has no `expectedBlobId`. Deleting a file another device just edited deletes the new version (`FileNodeSetService.php:198-215`). For the owner `destroy` is permanent (a hard delete from disk), not Trash; the web app moves to `.Trash` with an update and destroys from there. The client must do the same (File Provider delete = move to `.Trash`).
- **Modification time.** `modified` is the disk mtime, so it is the upload time. It can be set on create (for `onExists: newest`) but not on update (`SUPPORTED_UPDATE_PROPS` lacks it, `FileNodeSetService.php:50-52`). A synced file would show the time of the upload, not of the edit.
- **Hash pending.** A node whose true hash is pending always fails the version check (`FileNodeVersionCheck.php:58`). Files dropped in by DAV or out of band are in this state until the hash job runs; the client has to wait and retry, or ask the user.
- **Locks.** None over JMAP. WebDAV locks exist (`Dav/SabreServerFactory.php:129`) but belong to the DAV tree. A File Provider does not need locks; flagged only so nobody assumes them.
- **Version token strength.** 8 hex characters (32 bits) of the sha256 is the token. A false "unchanged" is one in about four billion per conflicting write. Acceptable, but worth a line in the spec.
- Conflict handling is entirely client-side: the server rejects with `versionMismatch`, the client makes the conflict copy.

## 4. Large files: present

- **Upload.** `POST /jmap/upload/{accountId}` streams a part (`routes/api.php`, `Http/Controllers/Api/V1/Jmap/JmapBlobController.php:51`), checks optional `Wgw-Part-Length` and `Wgw-Part-Sha256`, and a mismatch deletes the part. `BlobAssembly/set|append|finish|get` (capability `https://wegotworkspace.org/jmap/blob-assembly`, spec `1500-chunked-upload-api`) assembles parts in order, is safe to retry (`accepted`, `nextIndex`, `acceptedParts`), and answers with a final `blobId`; then `FileNode/set` attaches it (`attachInProgress` means repeat the same call). Limits are in the session: `maxSizeUpload` (the smaller of config and PHP `post_max_size`), `stepBudgetBytes`, `assemblyTtlSeconds`, `maxConcurrentUpload: 4`.
- **Download.** `GET /jmap/download/{accountId}/{blobId}/{name}` with single `Range`, `206`, `416`, `If-Range` (`JmapBlobController.php:169`, `RangeResponder`). A blob id with a true hash sends `ETag` and `immutable`; a hash-pending one does not.
- **Space.** `urn:ietf:params:jmap:quota` and `507`/`overQuota` when the disk is full.

Constraint, not a gap: the request budget. A part is bounded by `post_max_size` on small hosts, and each part, append, finish and set is a request while the host bans an IP above 60 requests per minute. A 1 GB file in 8 MiB parts is over 128 uploads. The client must pace itself, and part size comes from the session, never a constant.

There is no byte-level resume inside a part; a failed part is sent again whole.

## 5. Live updates and the traffic budget: half

How it works today (`docs/architecture/jmap-push.md`): `GET /api/v1/jmap/events/{types}/{closeafter}/{ping}` (`Http/Controllers/Api/V1/Jmap/JmapEventSourceController.php`) answers at once and never holds the connection; the client polls it. If a type's state differs from the per-type hash in `Last-Event-ID`, the body is one `state` event with a StateChange holding the new FileNode state, which the client passes to `FileNode/changes` as `sinceState`. Retry is `WGW_JMAP_PUSH_RETRY_MS`, default 3000 (`config/wgw.php:84`, `JmapEventSourceController.php:69`). Cost is one cheap read (about 15 to 60 ms in the doc's measurements, laptop numbers).

Does it fit?
- A native client uses the same door. Nothing server-side stops it: bearer auth, a type list of `FileNode`.
- **Rate limits.** The push route has its own bucket: 60 per minute per browser id (header `X-WGW-Browser-Id`), 300 per minute per account (`Http/RateLimiting/JmapPushRateLimiters.php:35`, `:38`). A native client without a browser id lands in the shared `none` bucket, so it needs its own id.
- **Budget.** The traffic budget spec (`2284-traffic-budget`) targets one browser: 3 s push while active (20/min), 6 s idle (10/min), 30 s hidden (2/min), inside a per-IP firewall of 60/min. Its non-goals list "Native DAV clients (they poll on their own schedule)", so a native client, a browser and a phone on one IP are not budgeted together. The server announces budget numbers in a response header (`app/Http/Middleware/SendTrafficBudget.php`, `Support/TrafficBudget.php`); a native client can read it, but nothing says it must.
- **Latency floor.** No held connection is a deliberate rule (shared host, few FPM workers), so notice time is the poll interval. Fine for files.
- **macOS shape.** The File Provider extension is a short-lived process Apple starts and stops. The polling belongs in the host app or a login agent, which calls `signalEnumerator` on a change. (Apple behaviour, from general knowledge; not tested here.)
- **iOS is open.** There is no background poller on iOS, and the server has Web Push only, not APNs. Until that is decided, an iOS client would refresh when the app or the Files picker is in front. Out of scope for the Mac spike, but it should be named in the spec.

## 6. Teams, ACL, sharing and auth

Visibility: present.
- A person sees `users/<me>`, `groups/<slug>` for each member Team, and the live per-person share roots (`FileNodeAccountSupport.php:77` `rootsFor`; `FileNodeVisibility::roots`). Archived Project folders are hidden from everyone (`FileNodeVisibility.php:51-55`). The feed, the query and `get` are all filtered by these roots.
- Rights come per node as `myRights` (`FileNodeMapper.php:148`, from `DriveShareAuthorizer`), so the client can set read-only items without guessing.
- Per decisions in memory (2026-11-26, Epic #2392): per-person sharing exists only on personal things; Team and Project things are reached through Team membership. For Drive, `.agents/specs/2392-personal-only-member-sharing/spec.md` lists Drive grants as out of scope for that Epic, so Drive still carries per-person grants on personal files. A client therefore sees three kinds of top level: my files, Team drives, shared with me (share roots whose parent is invisible; place them by `path`).
- Joining or leaving a Team, or any grant change, forces a resync (`cannotCalculateChanges`); nodes that leave sight arrive as `destroyed`.
- Guests have their own narrow account and are not a native-client case.

Auth: half.
- All `/jmap*` routes need `Authorization: Bearer <JWT>` (`Http/Middleware/AuthenticateWgwApi.php:29`). Access token lifetime 3600 s, refresh 14 days by default (`config/wgw.php:146-147`).
- `POST /auth/token` returns `access_token` in the body but the refresh token only as an HttpOnly cookie scoped to `/api/v1/auth` (`Http/Resources/Api/V1/AuthTokenResource.php:22`, `Services/Auth/RefreshCookie.php`). `POST /auth/refresh` reads only that cookie (`Http/Controllers/Api/V1/Auth/RefreshController.php:23`). A native client could keep a cookie jar, but then a 14-day credential lives in cookie storage shared between the app and the File Provider extension, with no device name and no revoke list for that device that I could find (not searched beyond `UserSessionRevoker`). A body or header refresh token, labelled per device, is the clean fix.
- Two-factor can answer a login with a challenge instead of tokens (`Http/Controllers/Api/V1/Auth/TokenController.php`, `auth/mfa-challenges/...`), so the client needs that flow. Not examined further.
- App passwords (`Services/Auth/AppPasswordService.php`, scoped by `Dav/Server/AppPasswordScopePlugin.php` to `files/users/<me>` or a Team) work for DAV and Meet Basic sign-in only. They are not accepted by JMAP.

## Server work the spec should carry

Required before a File Provider can ship:
1. **Native sign-in.** Refresh token in the response body (or a dedicated device-token flow), a device label, and a way to list and revoke it in Settings. Includes the two-factor challenge.
2. **Client modification time.** Accept `modified` on `FileNode/set` update (and create) as the stored mtime, so Finder shows the edit time.
3. **Conditional destroy.** `expectedBlobId` (or an equivalent) on `destroy`, so deleting a file that changed elsewhere reports a conflict instead of removing the new version.

Strongly advised:
4. **Paged `FileNode/changes`.** Honour `maxChanges` and return `hasMoreChanges`; scope the SQL to the caller's roots so cost does not follow server-wide writes.
5. **Native clients in the traffic budget.** A defined cadence (active, idle, background), a required `X-WGW-Browser-Id`-style device id, reading the budget header, and upload pacing from the same numbers. Decide how browser, Mac and phone share one IP's 60 per minute.
6. **A decision on iOS wake-ups** (APNs or foreground-only), recorded in the spec even if the Mac ships first.

Worth deciding:
7. Tombstone horizon (30 days) against a laptop shut for a month: a full resync is correct but expensive; a longer horizon, or per-device cursors, is an option.
8. Whether `FileNode/changes` should skip hidden dot paths for clients that ask (the tree capability could carry a flag), instead of each client filtering.

## What this means for the Swift side

Mapping, to be confirmed by the File Provider proof of concept (not tested here):
- Working set = `FileNode/query` keyset walk, then `FileNode/changes` for anchors; `cannotCalculateChanges` maps to an expired sync anchor and a re-enumeration.
- Item identity = `node_id`; item version = `blobId` (content) plus `parentId`/`name` (metadata).
- Edit = `FileNode/set` update with `blobId` and `expectedBlobId`; delete = update to `.Trash`; rename and move = update `name`/`parentId`.
- `myRights` = item capabilities.
- Upload and download are range- and part-based and must respect the request budget.

## What could not be verified

- Nothing was run against a live server; every statement is from reading code and specs on `origin/main`.
- The local checkout is 1483 commits behind `origin/main`, so this note was read from a copy of `origin/main`, not the working tree.
- Real-device behaviour of the File Provider (signing, background limits, iOS) is outside this step.
- The traffic numbers are the ones written in `docs/architecture/jmap-push.md`, measured on a laptop with a near-empty data set.
- I did not read every line of `FileNodeSetService`, so a few set error paths (for example exactly what `destroy` of a non-empty folder returns beyond `nodeHasChildren`) are not described.
