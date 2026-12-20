# ADR-0005 — Real `opencode` verification is opt-in

## Decision

One case runs the real `opencode` binary through `render-configs.py --verify`
against a scratch XDG tree. It runs only when `RUN_REAL_VERIFY=1`; otherwise it
is skipped with a message naming the variable.

## Why

- The fake `opencode` proves the *gate* — that an exit 1, an unreadable path, or
  a `kind=invalid` diagnostic blocks install. It cannot prove the real binary
  accepts the composed config, because the binary's parser is not the fake.
- Running the real binary by default would make the suite depend on which
  `opencode` version is installed, on its startup time, and on the closed `PATH`
  having it (ADR-0003 forbids that).
- The opt-in case is the single sanctioned exception to guards 3 and 4 in
  MOD-0001, through `Sandbox.sanction_host_fake()`: it refuses to act unless
  `RUN_REAL_VERIFY=1`, symlinks the host `opencode` into `<sb>/bin/opencode`,
  appends only that binary's own directory to `PATH`, and skips with a clear
  message when `shutil.which("opencode")` finds none on the host.
- `verify_opencode()` already builds the scratch tree
  (`render-configs.py:848-873`), so the opt-in case needs no product change.

## Alternatives rejected

| Alternative | Why not |
| --- | --- |
| Fake only | Leaves the real-binary acceptance unverified in automation; the manual `render --host <h> --verify` remains the check. |
| Always run the real binary | Nondeterministic across versions and machines; violates REQ-TEST-003. |

## Consequences

- On a machine with `opencode` installed, `RUN_REAL_VERIFY=1 python3 -m unittest
  tests.test_all` is the preflight before a real `render`.
- The skip is reported, not silent: `unittest.SkipTest("set RUN_REAL_VERIFY=1
  to run the real opencode binary")`.
