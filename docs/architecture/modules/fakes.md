# MOD-0002 — fake external binaries

**Purpose:** stand in for the two external programs the scripts call, so the
suite never touches the network or a real AI tool install.

**Must not do:** import test code, depend on the host environment, or perform
any real work (no network, no writes outside the sandbox).

**Dependencies:** the two scripts are POSIX shell (`#!/bin/sh`) or Python — no
third-party import. Direction: the scripts under test execute them; they log to
the sandbox.

**State owned:** `<sb>/ollama.log`, `<sb>/opencode.log` (append-only).

**Visibility:** public as executables; the test suite refers to them by name.

## PROVIDES

### ollama

    ollama <subcommand> [args...]

| Field | Content |
| --- | --- |
| Purpose | emulate `ollama pull <model>` (`setup.sh:338-375`) |
| Behaviour | append the full argv to `$FAKE_OLLAMA_LOG` (if set), one space-joined line per call; exit `0`; print `success` to stdout |
| Failure mode | exit `$FAKE_OLLAMA_FAIL` when set and non-zero (default `0`); print nothing |
| Other subcommands | record and exit 1 (the scripts only call `pull`) |
| Context | executed by `setup.sh` |

### opencode

    opencode debug config --standalone --print-logs

| Field | Content |
| --- | --- |
| Purpose | emulate the verification call `render-configs.py:848-873` |
| Behaviour | append argv to `$FAKE_OPENCODE_LOG` if set |
| Success response | print the path of the config it "loaded", `"$OPENCODE_CONFIG_DIR/opencode.jsonc"`, to stdout; exit 0 |
| Failure modes | `FAKE_OPENCODE_MODE` selects: `ok` (default); `fail` → exit 1, print a diagnostic line to stderr; `noread` → exit 0 with empty stdout (the config path never appears, `render-configs.py:791-793`); `invalid` → exit 0, stdout names the config path, stderr carries `configuration normalization diagnostic … kind=invalid … <config path>`; `unsupported` → same with `kind=unsupported` |
| Preconditions | `OPENCODE_CONFIG_DIR` is set by the verifier; a missing value is a fake error |
| Context | executed by `python3` via `subprocess` with `cwd` = the scratch directory |

## REQUIRES

- Write access to the directory named by `FAKE_OLLAMA_LOG` / `FAKE_OPENCODE_LOG`
  when set.

## OWNS

- The exact stdout/stderr shapes listed above. A change to
  `verify_problems()` (`render-configs.py:778-798`) is what they encode.

## INVARIANTS

1. No fake writes outside `$TMPDIR`, `$HOME`, or the log path it was given.
2. No fake opens a network socket.
3. A fake exits 0 by default, so an unpatched case exercises the happy path.
4. Both files carry mode 0755 in the repository.

## ERRORS

| Condition | Result |
| --- | --- |
| `opencode` run without `OPENCODE_CONFIG_DIR` | writes `fake-opencode: OPENCODE_CONFIG_DIR unset` to stderr, exit 90 |

## CONCURRENCY

None. Each fake is a separate short-lived process; the log is opened with
append semantics (`>>`), so interleaved calls cannot corrupt it.

## RESOURCES

Negligible; one process per invocation.

## VERIFICATION

| Clause | Proof | Test |
| --- | --- | --- |
| `ollama` records argv in order and exit 0 | host case | T-0030 |
| `ollama` failure propagates | host case | T-0035 |
| `opencode` `ok` passes verify | host case | T-0040 |
| `fail`, `noread`, `invalid` block install | host case | T-0056 to T-0058 |
| `unsupported` passes | host case | T-0059 |
| `opencode` absent on PATH warns and installs | host case | T-0060 |
