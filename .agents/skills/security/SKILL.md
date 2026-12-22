---
name: security
description: Security rules for the Files client: tokens, Keychain, sign-in, entitlements, untrusted server input, files on disk and logging. Use when a change touches any of these.
---

# Security

## Rules

**Tokens and Keychain**
- The refresh token lives only in the Keychain: the shared access group, `kSecAttrAccessibleAfterFirstUnlock`, not synchronizable, data protection keychain. Not in files, `UserDefaults`, the app group container or logs.
- The access token stays in memory.
- Handle every `OSStatus`. A locked Keychain is not "signed out": retry later.
- Delete only the items of the domain at hand, with a full query. Never a broad `SecItemDelete`, also not "to clean up on first launch".
- Refresh under the cross-process lock.

**Sign-in**
- `ASWebAuthenticationSession` with PKCE and a checked `state`. The app never sees the password.
- Accept the callback only for the sign-in that is running. Tokens never move to another host.

**Network**
- HTTPS only, with the system's certificate checks. No exception in `Info.plist`, no override in a delegate. A local test stack gets its own test configuration, not the shipped one.
- TLS 1.2 is the floor and TLS 1.3 the goal (D9). Set `tlsMinimumSupportedProtocolVersion` to TLS 1.2 explicitly where the platform has it (Linux has no App Transport Security), never lower, and show a connection below TLS 1.3 as the spec's warning.
- Do not send the token along on a redirect to another host.

**Server input is untrusted**
- A name can hold `/`, `:`, `..`, control characters or look-alikes. Escape it, and never build a path by joining strings.
- Check size and type before you allocate. Bound every list and every retry.
- Check the size of a download before you hand it to the system.

**Files and logs**
- Temporary files go in the domain's own temporary directory. Remove them after use.
- Log with `Logger`. Names, paths, accounts, hosts and tokens are `privacy: .private`. No request or response bodies.

**Protected configuration**
- `.entitlements`, `Info.plist`, the Keychain group and signing need a person. Ask for the smallest entitlement, and say what breaks without it.

## Checklist for the handoff

Answer these when the change touches sign-in, tokens, IPC, entitlements or parsing:

1. What can a hostile or broken server make the client do?
2. What can another process of the same user read or change?
3. What is left on disk after sign-out, and on a shared Mac?
4. What ends up in logs?
5. Which permission did this add, and why is a smaller one not enough?

The scans are a net, not proof. A secret that was committed is leaked: revoke it, and tell the user.
