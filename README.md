# Files client

A native Files client for WeGotWorkspace: your Drive as a folder in Finder on macOS, and later in the Files app on iOS. It is built in Swift on Apple's File Provider framework, with a shared Swift Package core.

## Status

Specification and guardrails only. No client code has been built here yet; the Swift package holds one helper and its test, so the checks have something to run. A throw-away spike proved the idea on a Mac; its findings are in the spec's `research/` folder.

- Spec: [`.agents/specs/000-native-files-client/spec.md`](.agents/specs/000-native-files-client/spec.md)
- Plan and chunks: [`plan.md`](.agents/specs/000-native-files-client/plan.md) and [`tasks.md`](.agents/specs/000-native-files-client/tasks.md)
- Research: [`research/`](.agents/specs/000-native-files-client/research/)

## Working here

```bash
scripts/setup.sh
```

```bash
scripts/done-gate.sh
```

The first turns on the git hooks, the second runs every check that CI runs. Rules are in [`AGENTS.md`](AGENTS.md), and what a person has to do is in [`docs/human-gates.md`](docs/human-gates.md).

## Related repository

The server is the [WeGotWorkspace](https://github.com/WeGotWorkspace/WeGotWorkspace) web repository. Paths such as `packages/api/...` and `docs/architecture/...` in the spec point into that repository, not into this one. The spec's `server` chunks change that repository; the `client` chunks change this one.

## Licence

GNU Affero General Public License, version 3 or later. See [`LICENSE`](LICENSE).

How the licence will work for an iOS release in the App Store is decision D1 in the spec. Until it is settled, see [`CONTRIBUTING.md`](CONTRIBUTING.md).
