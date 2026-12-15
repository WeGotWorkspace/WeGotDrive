---
name: clean-code
description: Swift style and structure for the Files client: concurrency, errors, size, naming and comments. Use when writing or refactoring Swift.
---

# Clean code in Swift

`swift format` decides about layout. This page is about the rest.

## Structure

- Logic is pure and lives in `WGWCore` or `WGWSync`. Framework code is a thin shell that translates.
- No Apple-only import in `WGWCore` or `WGWSync`. Put it behind a protocol.
- Pass in the clock, transport, store and random source. No singletons with state.
- One type, one reason to change. A source file stays under 800 lines; the gate enforces it. Split by responsibility, not into `+Extras`.
- No abstraction for a second case that does not exist yet.

## Concurrency

- Swift 6 mode, warnings are errors. Fix the design, do not silence the compiler.
- Shared mutable state lives in an actor. Values that cross are `Sendable` structs.
- An actor can change during every `await`. Check the state again after it, above all before a write or delete.
- `@unchecked Sendable`, `nonisolated(unsafe)`, `@preconcurrency` and `assumeIsolated` need a `// SAFETY:` comment that names the lock or queue.
- Structured tasks over loose `Task {}`. Honour cancellation, and treat a cancelled upload as "not acknowledged".
- An actor protects one process only. Between host and extension you need the file lock.
- Completion handlers from the framework: call each exactly once.

## Errors

- Typed errors that say what the caller can do: retry, ask, or give up.
- No empty `catch`. No `try?` on a write, a delete or a database call.
- No `!`, `try!` or `fatalError` on data from outside. A crash in the extension stops the person's sync.
- `switch` over our own enums without `default`, so a new case does not slip through.

## Data safety

A call that removes, moves or overwrites a file needs `// DATA-SAFETY: why`. It says why no unsent bytes can be lost here. "Cleanup" is not a reason.

## Names and comments

- Use the terms of the spec: domain, node, root, materialized, dirty, base version.
- A comment says why. Name the rule (`R3`) or finding (`V8`) when the code follows one.

## Smells

Look for: a `Bool` parameter that switches behaviour, state in two places, a path used as identity, an error turned into an empty list (the caller then thinks everything is gone), time from `Date()` inside logic, copied code.
