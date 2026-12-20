# Test plan

## Strategy

One level of testing: **black-box end-to-end, host-side**. Every case executes
the real scripts in a sandbox (ADR-0001) and asserts `contracts/cli.md`. There
is no on-target level; the subject is a host CLI. No unit level (ADR-0001).

| Level | What it proves | Where |
| --- | --- | --- |
| host E2E, real `bash setup.sh` / `python3 scripts/*.py` | CLI grammar, exit codes, file-system effects, guards, fakes | `T-0001`…`T-0150` |
| host E2E, opt-in real `opencode` | the real binary accepts the composed config | `T-0150` |
| static check | banned bash-4 constructs absent, syntax valid | `T-0140`…`T-0143` |

Not covered here, and why: internal Python function behaviour (no caller other
than the CLI), real `ollama` network pulls, real bash 3.2 execution (RISK-0004).

## Framework and layout

- stdlib `unittest`, discovery from `tests/` (ADR-0002).
- Files: `tests/harness.py`, `tests/compat.py`, `tests/fixtures.py`,
  `tests/fakes/{ollama,opencode}`, and eight `tests/test_*.py` modules
  (`architecture/overview.md`).
- One `Sandbox` per test method, created in the test body or `setUp`, closed in
  `addCleanup`; never shared between methods.

## Assertion rules

1. Assert on `RunResult.returncode`, on stdout/stderr substrings from the
   contract, and on the sandbox tree. Never on the host outside the sandbox.
   The static checks in `test_compat.py` read the checked-in `setup.sh`
   read-only through `compat.py` — the one exemption (ADR-0003, overview).
2. A read-only mode is proven with `snapshot()` before and
   `assert_unchanged()` after, not by absence of a particular file.
3. A write is proven by content and mode, not by existence alone.
4. `LSP_DEPS` output and other environment-dependent text are never asserted;
   its exit code is.
5. A failing assertion message includes argv, exit code, stdout, stderr.
6. A case that needs a fixture arranges it inside the sandbox copy
   (`<sb>/repo`), never in the checked-in tree.

## Determinism

- Closed environment (`architecture/data-model.md`), `TERM=dumb`, `NO_COLOR=1`,
  fixed locale.
- No network, no timers except the 60 s runner timeout.
- The two host profiles in `hosts/` are copied as-is; tests that need a
  profile-specific fixture write `hosts/<test-name>.jsonc` in the copy.
- `PYTHONDONTWRITEBYTECODE=1` is set so the `sync` import of the renderer
  leaves no `scripts/__pycache__` behind.
- A command that propagates an external tool's exit status (`ollama pull`)
  asserts that status, not 1 or 2.
- Baseline cases (`T-0001`…`T-0003`) assert the unmodified copy is clean; they
  fail if the checked-in repo is inconsistent, which is the intended alarm.

## Sandbox self-tests

The harness is the tool the suite trusts, so it is tested first:
`T-0004`…`T-0008` prove the copy, the guards, the snapshot oracle and result
capture. A suite where the harness is wrong is worse than none.

## Compatibility rule table (MOD-0003)

`setup.sh` must not use: `declare -A`, `mapfile`, `readarray`, `[[ -v ]]`,
`${x,,}`, `${x^^}`, `;;&`, `;&`, `|&`, `declare -n`. Comments that name them
are ignored (`README.md:183-185`).

## Pass / fail criteria

- Green: `python3 -m unittest discover tests` exits 0 with zero failures on the
  unmodified repo (REQ-TEST-020), with at most one skip (T-0150).
- Red blocks the real apply (`operations/build.md`).
- A guard error is a suite defect, not a product failure.

## Risks

| ID | Risk | Mitigation |
| --- | --- | --- |
| RISK-0001 | A test writes to the real `$HOME` | Guard 1 and the closed environment; every fixture lives under the sandbox; no case calls the scripts outside `Sandbox.run`. |
| RISK-0002 | The real `ollama` or `opencode` runs | Closed `PATH` with only sandbox dirs; guard 4; T-0006 proves it. The one exception is T-0150, gated by `RUN_REAL_VERIFY`. |
| RISK-0003 | The copy diverges from the tracked tree | Copy from the working tree, not `git archive`; exclude only `.git`, `__pycache__`, `.claude`, `.codex`, `.omx`, `docs`, `tests`. |
| RISK-0004 | A bash-4 construct slips in that the lint does not list | `bash -n` plus the documented rule table; a real bash 3.2 run stays a manual check on macOS. |
| RISK-0005 | Tests couple to message wording that is not in the contract | Assert on exit codes and contract substrings only; wording assertions go through `contracts/cli.md`. |
| RISK-0006 | Suite slows down as cases grow | One tree copy per case (~122 files); keep cases independent, no sleeps. |
| RISK-0007 | A host profile gains a `${VAR}` reference, breaking every suite run | Assumption A-4; the failure is loud (exit 2) and names the variable. |
| RISK-0008 | A product change makes a test stale but green (weak assertion) | Traceability table names the contract row each case checks; review the test with the contract diff. |
