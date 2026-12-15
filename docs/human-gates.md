# Human gates

What an agent cannot or may not decide. An agent reports these as "waiting for a person" and never as done.

## On every pull request

| Gate | Why a person |
|------|--------------|
| DCO sign-off on each commit | It is a legal statement |
| Marking ready, approving, merging | Wouter decides what lands |
| Changes to `.entitlements`, `Info.plist`, signing or the Keychain group | They decide what the app may reach, and a mistake can make stored logins unreadable |
| Changes to licences, invariants or the guardrails | Otherwise an agent can lower its own bar |
| Anything visible: windows, menus, texts, notifications, icons | UI waits for Wouter, with a screenshot |
| A change to the sync model or to decisions D1 to D8 | Product decision |

## Finder checklist (Wouter)

Automation could not click in Finder during the spike. Note the macOS version and what you saw, also when it went well. Use a test account and test files.

**Context menu** (V2, V16)
- [ ] Right-click a file that is only online: "Keep Downloaded" is there, and downloads it.
- [ ] Right-click a downloaded file: "Remove Download" is there. The cloud icon returns, and the file still opens.
- [ ] "Keep Downloaded" on a folder also covers a file that is added later.

**Signed out** (V2)
- [ ] Revoke the device. What does Finder show: a banner, a badge, a sign-in button, or nothing?
- [ ] Change a file while signed out, then sign in. The change goes up, and nothing is asked twice.

**Sign-out with unsent files** (D6)
- [ ] Go offline, change a file, sign out. The app names the right number of files.
- [ ] "Keep a copy": the app shows the folder, and the file in it has your last text.
- [ ] Save another file while the question is open. The question returns with a new number.

**System switch** (V1, O1)
- [ ] Add a first workspace on a macOS account that never had the app. The steps in the app match what System Settings shows.
- [ ] Add a second workspace. Is there a second switch?
- [ ] Turn the switch off and on. The app notices both.

**Conflict** (R1, V8)
- [ ] Change the same file here and on the web. You end up with two files, and Finder shows the right text in each.

**Installation** (V14)
- [ ] Download the notarised app in a browser, on a Mac that never ran the spike. It opens without a warning about the developer.
- [ ] Update from the previous version. The folder and the login are still there, and so is an unsent change.

## iPhone and iPad

A real iPhone is needed (V13). The simulator does not show the memory limit of the extension, background time or push. On the device: browse in the Files app, open a large file, save from another app, lock the phone during an upload, open again after a night.

## Legal, before the App Store (D1, L1)

- [ ] A lawyer reviewed the App Store exception to the AGPL, the DCO wording for it, and whether it covers TestFlight.
- [ ] The exception is in `LICENSE`. It is **not** there today.

Until then: no App Store submission, no outside code contributions. The Mac version outside the App Store does not wait for this review.

## Accounts and keys

The Apple Developer account, certificates, notarisation credentials, the Sparkle signing key and repository secrets belong to a person. An agent never asks for them in chat and never types them.
