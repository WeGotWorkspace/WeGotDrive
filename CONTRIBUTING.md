# Contributing

This repository does not accept outside code contributions yet.

The client is licensed under the AGPL, and the plan is to add an App Store exception to the licence text and to take contributions under a DCO (decision D1 in `.agents/specs/000-native-files-client/spec.md`). Until the exception text is reviewed and in `LICENSE`, code from outside contributors could block an App Store release, so pull requests with code are not merged.

What this means for now:

- Issues and ideas are welcome once the repository is public.
- Code changes come from the WeGotWorkspace team.
- New dependencies need a licence check before they are added. MIT, Apache-2.0, BSD and ISC are fine. GPL and AGPL code from third parties is not added without a decision.
- Code from the WeGotWorkspace web repository is not copied here, because outside contributions there are not covered by the planned exception.

## For the team

- Run `scripts/setup.sh` once per clone, and `scripts/done-gate.sh` before you push. You need Xcode with Swift 6.2 or later, and Python 3.
- Sign off each commit with `git commit -s`. With that line you state the [Developer Certificate of Origin](https://developercertificate.org/). Only a person can; agents leave it out.
- Agents follow [`AGENTS.md`](AGENTS.md). What they may not decide is in [`docs/human-gates.md`](docs/human-gates.md).
