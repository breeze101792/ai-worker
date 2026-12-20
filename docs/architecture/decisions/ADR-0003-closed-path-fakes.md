# ADR-0003 — Closed `PATH` with fake `ollama` and `opencode`

## Decision

Every command runs with `PATH=<sb>/bin:<sb>/tools`, where `<sb>/bin` holds only
the fakes the case asked for and `<sb>/tools` holds symlinks to the fixed
system tool set. Nothing else is on `PATH`.

## Why

- `setup.sh` calls `ollama` and `shutil.which("opencode")` controls whether the
  verify gate runs (`setup.sh:338-375`, `render-configs.py:848-853`). On the
  maintainer's machine a real `ollama` and a real `opencode` exist. Inheriting
  the shell's `PATH` would let a case pull gigabytes, or run the real binary's
  verification with unpredictable output.
- A closed `PATH` makes "the binary is missing" a one-line fixture: omit the
  fake. With an inherited `PATH`, that case is impossible without mutating
  directories on the host.
- It is a fail-closed guard: a script that starts calling an undeclared tool
  fails loudly in the suite instead of silently working on one machine.
- It replaces `unittest.mock.patch` for `subprocess`/`shutil.which`: the fake is
  a real executable, so the product code path is unchanged.

## Alternatives rejected

| Alternative | Why not |
| --- | --- |
| Inherit `PATH`, expect the user to have no real `ollama` | Not enforceable; a real binary makes the test slow, networked, or wrong. |
| Prepend fakes to inherited `PATH` | "Missing binary" cases break, and a renamed real binary still leaks in. |
| `mock.patch` inside an imported module | The scripts run as processes, not imports; would force the product change of ADR-0001. |

## Consequences

- The tool list A-5 must be maintained: adding `git` or `jq` to `setup.sh`
  means adding it to the list in `harness.py`. A missing tool surfaces as its
  own `HarnessError` at `create()`, not as a confusing command failure.
- `LSP_DEPS` checks (`setup.sh:261-283`) run against a `PATH` without `go` or
  `rust-analyzer`; their output is environment-independent under this design:
  always "missing". Tests must not assert on that block except its exit code.
- Python's own subprocesses inherit the same closed `PATH`.
