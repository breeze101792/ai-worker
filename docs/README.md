# claude-worker — test architecture design

Entry point for the design of the end-to-end test suite for `setup.sh`,
`scripts/render-configs.py`, and `scripts/sync-agents.py`.

Domain profile: **cli**. Design covers the test suite only; the tool itself is
described in `README.md` at the repo root.

## Index

| ID | Document | Status |
| --- | --- | --- |
| — | [requirements/requirements.md](requirements/requirements.md) | final |
| — | [requirements/scope.md](requirements/scope.md) | final |
| — | [requirements/flows.md](requirements/flows.md) | final |
| — | [requirements/features/custom-llm.md](requirements/features/custom-llm.md) | final |
| — | [architecture/overview.md](architecture/overview.md) | final |
| MOD-0001 | [architecture/modules/harness.md](architecture/modules/harness.md) | final |
| MOD-0002 | [architecture/modules/fakes.md](architecture/modules/fakes.md) | final |
| MOD-0003 | [architecture/modules/bash32-lint.md](architecture/modules/bash32-lint.md) | final |
| MOD-0004 | [architecture/modules/setup-ui.md](architecture/modules/setup-ui.md) | final |
| — | [ui/screens.md](ui/screens.md) | final |
| — | [architecture/data-model.md](architecture/data-model.md) | final |
| ADR-0001 | [architecture/decisions/ADR-0001-e2e-sandbox.md](architecture/decisions/ADR-0001-e2e-sandbox.md) | final |
| ADR-0002 | [architecture/decisions/ADR-0002-stdlib-unittest.md](architecture/decisions/ADR-0002-stdlib-unittest.md) | final |
| ADR-0003 | [architecture/decisions/ADR-0003-closed-path-fakes.md](architecture/decisions/ADR-0003-closed-path-fakes.md) | final |
| ADR-0004 | [architecture/decisions/ADR-0004-no-product-change.md](architecture/decisions/ADR-0004-no-product-change.md) | final |
| ADR-0005 | [architecture/decisions/ADR-0005-opt-in-real-verify.md](architecture/decisions/ADR-0005-opt-in-real-verify.md) | final |
| ADR-0006 | [architecture/decisions/ADR-0006-bash-tui.md](architecture/decisions/ADR-0006-bash-tui.md) | final |
| ADR-0007 | [architecture/decisions/ADR-0007-custom-overlay.md](architecture/decisions/ADR-0007-custom-overlay.md) | final |
| IF-0001 | [contracts/cli.md](contracts/cli.md) | final |
| IF-0005 | [contracts/cli.md](contracts/cli.md) | final |
| IF-0006 | [contracts/cli.md](contracts/cli.md) | final |
| IF-0004 | [contracts/fakes.md](contracts/fakes.md) | final |
| — | [contracts/api.md](contracts/api.md) | N/A |
| — | [contracts/schemas.md](contracts/schemas.md) | N/A |
| — | [contracts/registers.md](contracts/registers.md) | N/A |
| — | [contracts/protocols.md](contracts/protocols.md) | N/A |
| — | [testing/TEST_PLAN.md](testing/TEST_PLAN.md) | final |
| — | [testing/cases.md](testing/cases.md) | final |
| — | [testing/trace.md](testing/trace.md) | final |
| — | [operations/build.md](operations/build.md) | final |
| — | [operations/repos.md](operations/repos.md) | final |
| — | [operations/deploy.md](operations/deploy.md) | N/A |
| — | [operations/calibration.md](operations/calibration.md) | N/A |

## Decision in one paragraph

The suite is black-box and end-to-end. Each case copies the working tree to a
temporary directory, builds a closed `PATH` with fake `ollama` and `opencode`
binaries plus symlinks to the few system tools the scripts call, and runs the
real scripts with `HOME` pointing into that sandbox. Every verb, flag, exit
code, refusal, and file-system effect in `contracts/cli.md` is asserted there.
No product script changes. stdlib `unittest`, zero dependencies, no network.

## Feature addition — `setup.sh ui`

`scripts/setup-ui.sh` (MOD-0004) is an interactive front end to the existing
commands: it picks host, tools, groups, and mode, shows the exact command, and
runs it in the foreground. A bare `setup.sh` opens it on a terminal; tools are
pre-checked from what is installed, and `core` alone is the default group.
The last successful non-dry, non-check run also writes `<repo>/.ui-state`
(gitignored, IF-0006), which seeds the boxes on the next launch. Screens are in
[ui/screens.md](ui/screens.md);
requirements REQ-UI-001…019 in
[requirements/requirements.md](requirements/requirements.md); cases
T-0160…T-0190, T-0218…T-0230.

## Feature addition — custom overlay (`../custom_llm`)

A standalone folder outside this repo holds host-local system-prompt text
(`AGENTS.md`) and skills (`skills/<name>/`). `setup.sh link` links the prompt to
`~/.config/opencode/LOCAL.md` and `~/.claude/LOCAL.md` and the skills flat into
all three skill directories; `render-configs.py` appends the text to the Codex
`developer_instructions`. The shared docs stay symlinks; the include hooks are
one line in `opencode/opencode.jsonc` and `claude/CLAUDE.md`. Spec in
[requirements/features/custom-llm.md](requirements/features/custom-llm.md),
requirements REQ-OVL-001…008, contract IF-0005, decision ADR-0007, cases
T-0200…T-0217.

## Open questions

None. All decisions are recorded in the ADRs; assumptions are listed in
[requirements/scope.md](requirements/scope.md).
