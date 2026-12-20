# Architecture overview

## Components

```
tests/
├── __init__.py         makes `tests` a package (`from tests import harness`)
├── harness.py          MOD-0001  sandbox, guards, runner, snapshot, diagnostics
├── compat.py           MOD-0003  bash 3.2 static rule check
├── fixtures.py         shared data for the cases: target paths, markers, profiles
├── fakes/
│   ├── ollama          MOD-0002  records `pull` argv
│   └── opencode        MOD-0002  emulates verification outcomes
├── test_parse.py       cases: argument parsing, host/group selection
├── test_pull.py        cases: pull
├── test_render.py      cases: render and render-configs.py CLI
├── test_link.py        cases: link and list-groups
├── test_sync.py        cases: sync CLI
├── test_all.py         cases: all, and the opt-in real verify
├── test_compat.py      cases: bash 3.2 rule
├── test_overlay.py     cases: custom overlay (`../custom_llm`, T-0200…T-0217)
└── test_harness.py     cases: harness self-tests and clean baseline
```

Dependency direction, acyclic:

```
test_*.py ──► harness.py ──► fakes/ (copied or linked into the sandbox)
                 │
compat.py ◄──────┘  (test_compat.py uses compat.py and harness.py)
```

The scripts under test never import the test code. They reach the fakes only
as executables on `PATH`, and reach the sandbox only through `HOME`, cwd and
`PATH`.

## Data flow of one case

1. The case asks the harness for a `Sandbox`.
2. `Sandbox.create()` makes `repo/`, `home/`, `bin/`, `tools/`, `tmp/`, copies
   the working tree to `repo/`, copies the requested fakes into `bin/`, and
   symlinks the fixed system tool set into `tools/`.
3. The case optionally mutates `repo/` (edit a general source, inject a foreign
   key into a mirror, add a host profile).
4. `sandbox.run(["link", "opencode", "--host", "nixlab"])` checks the guards,
   builds the closed environment, runs `bash setup.sh …` with `cwd=repo`, and
   returns a `RunResult`.
5. The case asserts on `RunResult` and on the sandbox tree, using
   `snapshot()` / `assert_unchanged()` for no-write proofs.
6. `tearDown` removes the sandbox unless `KEEP_SANDBOX=1` and the case failed.

## Modularization decision

Three modules, each justified:

| Module | Trigger |
| --- | --- |
| MOD-0001 harness | Every case needs the same isolation, guard, runner and snapshot logic; without one module it would be duplicated across eight test files and the safety guard would have eight chances to be wrong. |
| MOD-0002 fakes | The fakes are executed by the scripts under test in a separate process, not imported. Keeping them as executables makes the emulated binary a real process boundary, which is what `shutil.which` and `subprocess` see. |
| MOD-0003 bash32 lint | The banned-construct list is a documented rule (`README.md:183-185`) with its own verification; isolating it lets the rule be self-tested with fixture strings. |

Test files are not modules: they hold cases, not boundaries. They call only
`harness`'s PROVIDES.

## Boundary rule

`tests/harness.py` is the only place that constructs an environment, runs a
process, or touches the sandbox tree. A case reaches the sandbox only through
the harness accessors (`run`, `read_text`, `write_text`, `append_text`,
`symlink`, `readlink`, `remove`, `chmod`, `set_mtime`, `snapshot`,
`assert_unchanged`). A case file that opens a sandbox path directly is a review
finding. Two exemptions: the opt-in real-verify case (T-0150) adds the host
binary to the sandbox through the harness, and the static checks in
`test_compat.py` read the checked-in `setup.sh` read-only via `compat.py`.

## What an assertion is allowed to claim

Only what `contracts/cli.md` and `contracts/fakes.md` state, plus the
filesystem tree of the sandbox. No assertion depends on the host machine:
absolute paths, host LSP state (`LSP_DEPS`), or a real `ollama`/`opencode`
install.
