---
name: swift-client
description: The sync model of the Files client as working rules: item identity, versions, conflict rules R1 to R10, reconcile, the sync anchor, traffic and sign-out. Use for any code that reads, writes, syncs, resolves conflicts or signs out.
---

# Swift client: the sync model as rules

The source is [spec.md, "Sync model"](../../specs/000-native-files-client/spec.md#sync-model). When this page and the spec differ, the spec wins; fix this page.

## Who knows what

- The **server** is the truth for the tree and for content versions.
- The **system** (File Provider) is the truth for what is on disk and what is dirty. There is no outbox of our own.
- **Our store** is a cache of the server. Deleting it must always be safe. If your change makes that untrue, the change is wrong.

## Identity and versions

- Item identity is the server's `node_id`. It survives rename, move and new content. Never use a path as identity.
- Synthetic items (root, "Shared with me", trash) start with `wgw:`.
- The content version is the `blobId`. It changes with the content.
- The metadata version hashes `parentId`, `name`, `myRights` and the offline-rule revision.
- A node whose hash is still pending fails every version check. That means "retry later" (R10), not "conflict".

## What a write may never do

- Go out without the base version (`expectedBlobId`).
- Use `onExists: "replace"`. It destroys the target and its shares.
- Turn a version mismatch into a retry with the newer version. That is an overwrite.
- Report success to the system before the server acknowledged those exact bytes.
- Destroy a node, except from Trash when the user asked for it. Delete means: move to `.Trash`.
- Repeat a create that may have succeeded without looking first.

## Conflict rules

| Rule | Situation | Result |
|------|-----------|--------|
| R1 | Local edit, server has another version | Server version stays. Local bytes become a conflict copy beside it. |
| R2 | Local edit of a node that is gone | Local bytes become a new file in the old parent, else in `Recovered`. |
| R3 | Local delete, server version changed | Not deleted. The server version returns and the person is told. |
| R4 | Create, the name exists | Same hash: adopt. Other content: conflict copy. Folder: merge into it. |
| R5 | Rename or move on both sides | Last writer wins on name and parent. No bytes at risk. |
| R6 | Write, rights became read-only | Copy in Personal's `Recovered`. Nothing writable: stays dirty, "needs attention". |
| R7 | Write into a folder that is gone | As R2, nearest surviving ancestor. |
| R8 | Remote edit, local file clean | No conflict. Announce the new version. |
| R9 | Two local edits while offline | One modify: latest content, original base version. |
| R10 | Version check fails, hash pending | Retry with backoff, then "needs attention". No conflict copy. |

The decision is a pure function in `WGWSync`: state in, decision out, no I/O.

**Order matters:** upload the conflict copy, get the acknowledgement, and only then refresh the original. The other order loses data when the process is killed in between.

## Change feed and reconcile

- The system's sync anchor is our own `rev` counter, never the JMAP state.
- One server batch is one transaction: rows, `change_log`, new state. Signal the system after the commit.
- `cannotCalculateChanges` starts a **reconcile**: walk the tree, compare, write differences. Never empty the store and refill it. The system would see every item deleted.
- A list that failed halfway says nothing about what is gone. Write deletes only after a complete walk.
- An interrupted reconcile keeps the old state and starts again.
- Drop hidden dot folders and their descendants, except `.Trash`.

## Traffic, refresh, sign-out

- Every request goes through the pacer, which is shared by all processes. The server's numbers win over ours.
- Token refresh takes the cross-process lock, reads the Keychain again, and refreshes only if nobody else did.
- Sign-out counts unsent files, asks, and **counts again** just before removal. `.removeAll` only after Discard.
- Paused means no requests at all. Resume pulls the feed before it uploads.

## How to run the tests

| Tests | Command | State |
|-------|---------|-------|
| Pure logic and models | `swift test` | Works today, with one small test |
| Contract tests, real local stack | `swift test --filter ContractTests` | Comes with `core-jmap-client` |
| Mount tests in Finder | a script, on a real domain | Comes with `provider-read-only` |

Contract tests run against a local stack from a pinned server release, never against a hosted instance. One suite at a time. Update this table when a chunk brings the real command.

`swift test --filter Name` exits 0 when nothing matches. Look at the number of tests that ran.
