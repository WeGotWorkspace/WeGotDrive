# Third-party agent skills: review

Nothing from this list is installed or copied. The maintainer decides. Read in December 2026, at the commits below, from [Swift-Agent-Skills](https://github.com/twostraws/Swift-Agent-Skills), a list of links. Every skill is its own repository with its own MIT licence file, so the licence allows use here as long as the notice stays with the text.

| Skill | Commit | Content | Found | Advice |
|-------|--------|---------|-------|--------|
| [Swift Concurrency Pro](https://github.com/twostraws/Swift-Concurrency-Agent-Skill) | `bee3f69ba17142da148d3c5406f148ed62592b69` | Actors, reentrancy, cancellation, Swift 6.2 | Read in full. Clean. Points to the author's other skills. | Pin and copy |
| [Swift Testing Pro](https://github.com/twostraws/Swift-Testing-Agent-Skill) | `2d6bba14a3c8bf3694f218b92fffe617c41ae43e` | Swift Testing, parameters, async tests | Read in full. Clean. Says not to second-guess it; our `testing` skill must win. | Pin and copy |
| [Swift Security Expert](https://github.com/ivan-magda/swift-security-skill) | `09d30b9b657ff917bc6a59c82017e97b0537dea0` | Keychain, CryptoKit, certificates | Main file read, the 14 references only searched. Asks the agent to advertise the repository on certain days. Recommends deleting all Keychain items on first launch, which could wipe the login the extension shares. | Write our own (done in `security`) |
| [SwiftUI Pro](https://github.com/twostraws/SwiftUI-Agent-Skill) | `f2920b63995263f57b3e198674e89a602efba6d2` | Views, data flow, performance | Read in full. Mostly iOS. Claims about the newest systems are not verified. "Never use GCD" does not fit File Provider callbacks. | Write our own, when there is UI |
| [Background Execution](https://github.com/n0an/Background-Execution-Agent-Skill) | `a29ddf879308bc6cb0d5add020533701baa7fe67` | Background tasks on iOS | Main file read, references searched. Nothing on File Provider. | Skip, look again at `ios-shell` |
| [iOS Accessibility](https://github.com/dadederk/iOS-Accessibility-Agent-Skill) | `dcc3a36ce1d0099341d545c1af4eb5a8c989bf66` | VoiceOver, Dynamic Type on iOS | Main file read, references searched. No macOS. | Skip for the Mac |

None of the six asks an agent to fetch and run code, use `sudo`, send data out or ignore its instructions, as far as was read. Git history was not reviewed.

For macOS accessibility, [apple-accessibility-skills](https://github.com/rgmez/apple-accessibility-skills) at `2fff4d8bcf82d5f1a99e31ac8fda72698d5ff3a3` (MIT, has an AppKit part) is the better source to write our own from, when the menu bar app starts.

**If one is adopted:** copy the files at that commit, with the licence and a source line, into `.agents/skills/<name>/`, remove promotion, read every file first, and add a line to `THIRD_PARTY_NOTICES.md`. Never an installer that follows the latest version. `AGENTS.md` and our own skills win when they disagree.
