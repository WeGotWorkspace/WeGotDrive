# Files client spike, step 2: File Provider proof of concept (findings)

Source: ad-hoc. Code: `spikes/files-client/` (uncommitted, location provisional). Tested on macOS 26.6.2, Xcode 27.3, Swift 6.4, against a local own API stack (origin/main `6a6a8810a`, SQLite, php -S), account `admin`.

## What was built
- `WGWFilesCore` (Swift Package, Foundation only, no macOS-only APIs): JMAP client, auth, FileNode operations, chunked upload (BlobAssembly), download, change feed, doorbell poll. This is the part iOS reuses.
- `WGWFilesProvider` (File Provider extension, `NSFileProviderReplicatedExtension`): enumerators (folders, trash, working set), `item(for:)`, `fetchContents`, `createItem`, `modifyItem`, `deleteItem`.
- `WGWFilesHost` (host app, sandboxed): registers the domain, polls the JMAP event source ("doorbell") and calls `signalEnumerator(.workingSet)`.
- `wgwfiles-cli`: exercises the core without Finder.

## Verified in Finder (real mount `~/Library/CloudStorage/WGWFiles-<domain>`)
| Scenario | Result |
|---|---|
| Folder shows, hidden dirs (`.notes`, `.attachments`) absent, `.Trash` shown as Trash | works |
| Open file, download on demand (30 MB, hash identical) | works (about 0.45 s locally) |
| Create file / folder, move + rename, edit and write back (new blobId on server) | works |
| Create 40 MB and 60 MB file (BlobAssembly in 8 MiB parts, hash identical) | works, extension peak 34 MB RSS |
| Remote create / edit via API arrives in the folder | works, 1 to 2 s after the change (doorbell 3 s poll) |
| Delete through Finder "Move to Trash" | works: node moves into `.Trash`, nothing destroyed |
| Offline create (server stopped), then server back | extension retries, file uploads on its own |
| Local edit while a remote edit is pending (conflict) | detected via blobId compare; server version kept, local text uploaded as `name (conflict <date>).ext` |

## Known gaps and not verified
- After a conflict the local file `remote.txt` kept showing the local text although the server holds the remote version; the system did not refetch within 40 s. Data is not lost (conflict copy has the local text, server has the remote text), but the folder view is inconsistent until fixed. Not investigated further.
- "Rename during upload" was not truly exercised: local copy plus upload takes under 1 s, the rename landed before the system picked the file up. Only the final-name case is proven.
- Not tested: very large files (over 1 GB), many files (thousands) and enumeration paging (server `FileNode/changes` has no paging), sleep/wake, multiple accounts, shared Team folders and ACL differences, two-factor sign-in, quota errors, a second Mac as second actor (the API acted as the second actor), upgrading the extension while mounted, permanent delete from Trash ("Delete immediately").
- iOS: nothing could be verified without a real iPhone. Core compiles for iOS 17 as a package target but was only run on macOS. A File Provider extension on iOS cannot hold a doorbell connection; wake-up needs APNs or silent push, which the server does not offer to native clients yet.
- Measurements are from one local machine with a local server: latency and memory numbers are indicative only. Memory for the extension: 19 to 34 MB RSS in the run; no background-time limit was hit.
- Traffic: doorbell polls every 3 s (about 20 requests per minute per device, idle) plus the extension's own calls. Fine against the 60 per minute per browser id limit, but eats a third of it; the host also rang on its own changes (no self-suppression). Native clients are not yet in the traffic budget.

## Bypassed or faked (documented as asked)
1. **Refresh token**: the server only returns it as `Set-Cookie` (HttpOnly). The core parses the header by hand and resends it as `Cookie` on `/auth/refresh`; rotation works (verified). Needs a real native token flow server-side.
2. **Credentials sharing**: host and extension share a JSON file in `~/.wgw-files-spike/` through a sandbox temporary-exception entitlement. A real build uses Keychain access group plus app group.
3. **Client mtime**: not settable; the server sets modified = upload time. Finder shows upload time, not the file's own mtime.
4. **Conditional delete**: not available, so delete = move to `.Trash` with `expectedBlobId` for files; folders unconditional.
5. **Sign-in**: password sign-in against `/auth/token` in the CLI; no UI, no two-factor.
6. **Self-host test server**: own stack, not a production host. No server code was changed.

## Signing, entitlements, notarization (discoveries)
- Ad-hoc signing (`codesign -s -`) is enough for the system to accept the extension on this Mac. The earlier `-2001/-2014` errors were caused by a missing `NSExtensionFileProviderSupportsEnumeration=true` in the extension Info.plist (plus `CFBundleSupportedPlatforms`), not by signing.
- No code-signing identity exists on this Mac and Xcode has no Apple ID. Everything above ran without an Apple Developer account.
- The user must switch the provider on once in System Settings (General, Login Items and Extensions, File Providers). Until then the domain is `domainDisabled` (FP -2011). A shipping app needs onboarding text for this.
- App sandbox was kept on for host and extension. App groups were not used (a Team-ID-prefixed group needs a developer account).
- Not done, needs a Developer ID identity: hardened-runtime signing with a real identity, notarization (`notarytool`), and distribution outside the App Store (DMG). Those must be done in the build step; they could not be tried here.
- Build is a hand-assembled bundle (`build.sh`), no Xcode project. A real project (Xcode, shared Swift Package, macOS and iOS targets) is the next step.

## Server work list (unchanged from step 1, now confirmed by use)
Native sign-in without cookie, client `modified` on create/update, conditional destroy, paged `FileNode/changes`, native clients inside the traffic budget, wake-up path for iOS. New from this spike: a way to suppress self-rings of the doorbell for the same browser id.
