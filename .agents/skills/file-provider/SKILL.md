---
name: file-provider
description: What the spike taught about Apple's File Provider on macOS: setup traps, domains, content policy, eviction, domain removal, sign-in errors, and what is still unproven. Use when working on the extension, a domain or anything Finder shows.
---

# File Provider

Evidence: [poc-findings.md](../../specs/000-native-files-client/research/poc-findings.md) and [poc-findings-step3.md](../../specs/000-native-files-client/research/poc-findings-step3.md). One Mac, macOS 26.6.2, ad-hoc signed, local server. Treat timings as hints.

## Setup traps

- The extension's `Info.plist` needs `NSExtensionFileProviderSupportsEnumeration` set to true, and `CFBundleSupportedPlatforms`. Without them you get errors -2001 and -2014, which look like signing problems and are not.
- Ad-hoc signing is enough to run locally. The Keychain access group and app group need a Developer ID team.
- Each domain is **off** until the person switches it on in System Settings, General, Login Items and Extensions, File Providers. An app cannot do it for them. Removing and adding a domain switches it off again.
- `userEnabled` says true while the switch is off. Do not trust it.
- While a domain is off, opening its folder **blocks** until a timeout and the extension gets no calls. Never list a domain folder on the main thread or in a test without a timeout.

## Domains and processes

- One domain is one workspace plus one account. The system runs one extension process per domain.
- The system starts and kills the extension when it likes. Keep nothing important in memory only.
- Host and extension share state through the app group container and the Keychain group, with a file lock.

## Content policy (automatic download)

- Set `contentPolicy` per item: `.downloadEagerlyAndKeepDownloaded`, or `.inherited`.
- The system reads it when the item is **announced**. After a rule change, raise the metadata version of the affected items and announce them again, or nothing happens.
- The system downloads on its own schedule, about a minute in the spike. A test has to wait for `dataless` to go away, not assert at once.

## Evict

- `evictItem` makes a clean file `dataless`; opening it downloads it again.
- A keep-downloaded item refuses with `NSFileProviderErrorNonEvictable` (-2008). That is correct: show "kept", do not work around it.
- Only evict what is clean. Dirty items are skipped, never forced.

## Remove a domain

- `removeDomain(domain, mode: .preserveDirtyUserData)` returns a folder beside the old mount, with only the unsent files and their parent path. Tell the person where it is.
- A clean file or an empty unsent folder is not kept.
- `.removeAll` only after the person chose Discard.
- In a folder that was never opened online, creating a file offline times out. There is then nothing dirty to keep. A test must open the folder first.

## Not signed in

- Answer `notAuthenticated` for every call. Shell reads then fail with "Operation not permitted", writes with EAUTH.
- After sign-in: `signalErrorResolved(.notAuthenticated)`, then signal the working set. Waiting work goes up by itself. Do not add the domain again.

## Errors to the system

- Give back an error the system can retry (`serverUnreachable`, `notAuthenticated`, `insufficientQuota`). The item then stays dirty, which is safe.
- Call every completion handler exactly once, on every path, also on cancel.
- Never answer `noSuchItem` for an item you merely failed to look up. The system removes it locally.

## Known problem from the spike

After a conflict the local file kept showing the local text for 40 seconds and more, while the server had the other version. No data was lost, but the folder was wrong. Fixing it is part of `provider-write-path` (V8).

## Not proven: do not assume

Full list: [spec.md, "Verification points"](../../specs/000-native-files-client/spec.md#verification-points-not-blocked-on-to-be-proven-in-the-named-chunk). The ones people assume most:

| Point | Id |
|-------|----|
| Detecting the system switch | V1 |
| What Finder shows when signed out; its Keep Downloaded and Remove Download menu | V2 |
| Low disk space, files over 1 GB, thousands of files, sleep and wake | V3 to V6 |
| Rename during upload | V7 |
| Trash and restore for Team files | V9 |
| Upgrading the extension while mounted; Delete Immediately | V11 |
| Counting materialized and pending items through the system's enumerators | V12, V21 |
| Resume after offline with `signalErrorResolved(.serverUnreachable)` | V15 |
| Pausing with the framework's disconnect | V17 |
| Everything on iOS | V13 |

When you prove one, write the result in the spec and change this page.

## Looking at a real mount

```bash
fileproviderctl dump          # domains, items, policies, pending work
ls -lO <folder>               # "dataless" means not on disk
log stream --predicate 'subsystem == "<our subsystem>"'
```

An agent cannot click in Finder. Those checks are for a person: [human-gates.md](../../../docs/human-gates.md). Use a test domain of your own, never someone's existing one.
