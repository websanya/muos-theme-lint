# Engineering & QA Rules (`muos-theme-lint`)

## Core Testing Rule (No Test, No Merge)

1. **Paired fixtures for every rule:** Because `muos-theme-lint` gates other repositories' CI pipelines, every lint rule must ship with both a `good` fixture (must pass) and a `bad` fixture (must emit the exact expected error/warning code).
2. **Bug fixes:** Every bug fix or false-positive fix must ship with a regression test that fails before the fix and passes after.
3. **Safe rollout:** New rules that may flag existing themes should ship as `warning` in a minor release before being promoted to `error` in a later release.
4. **Action self-test:** Every PR must pass `ruff check`, `pytest`, `bandit -q -ll`, and the composite GitHub Action self-test in `.github/workflows/ci.yml`.

## Security Invariants

- Reject symlinks and paths resolving outside the theme directory, enforce file size caps before reading bytes, reject XML `DOCTYPE`/`ENTITY` across the full file, and run `python3 -P` in `action.yml`.
