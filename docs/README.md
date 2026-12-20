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
| — | [architecture/overview.md](architecture/overview.md) | final |
| MOD-0001 | [architecture/modules/harness.md](architecture/modules/harness.md) | final |
| MOD-0002 | [architecture/modules/fakes.md](architecture/modules/fakes.md) | final |
| MOD-0003 | [architecture/modules/bash32-lint.md](architecture/modules/bash32-lint.md) | final |
| — | [architecture/data-model.md](architecture/data-model.md) | final |
| ADR-0001 | [architecture/decisions/ADR-0001-e2e-sandbox.md](architecture/decisions/ADR-0001-e2e-sandbox.md) | final |
| ADR-0002 | [architecture/decisions/ADR-0002-stdlib-unittest.md](architecture/decisions/ADR-0002-stdlib-unittest.md) | final |
| ADR-0003 | [architecture/decisions/ADR-0003-closed-path-fakes.md](architecture/decisions/ADR-0003-closed-path-fakes.md) | final |
| ADR-0004 | [architecture/decisions/ADR-0004-no-product-change.md](architecture/decisions/ADR-0004-no-product-change.md) | final |
| ADR-0005 | [architecture/decisions/ADR-0005-opt-in-real-verify.md](architecture/decisions/ADR-0005-opt-in-real-verify.md) | final |
| IF-0001 | [contracts/cli.md](contracts/cli.md) | final |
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

## Open questions

None. All decisions are recorded in the ADRs; assumptions are listed in
[requirements/scope.md](requirements/scope.md).
