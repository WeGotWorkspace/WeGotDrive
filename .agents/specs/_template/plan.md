# Title

Derived from [spec.md](./spec.md).

## What exists

- Fact. `path: file:line`

## Considered

Considered: option — rejected, because reason.

## Invariants

- What must always hold, and what breaks if it does not. Proof: `cmd: swift test --filter NameTests`

Each one needs a row in `.agents/invariants.json`.

## Chunks

### Chunk A: Name

- **id:** `short-id`
- **Skill:** developer
- **Inputs:** `path: file:line`
- **Done when:** a state that can be checked.
- **Verify with:** a command or a named checklist.
- **Parallel with:** none

## Test plan
