# Scope

## Must-have

- `tests/harness.py`: sandbox creation, path guards, command runner, tree
  snapshot, no-write assertion, failure diagnostics.
- `tests/fakes/ollama` and `tests/fakes/opencode`: the two external binaries the
  scripts call, emulated per `contracts/fakes.md`.
- End-to-end cases for every verb and flag in `contracts/cli.md`, listed in
  `testing/cases.md`.
- The bash 3.2 static check (`README.md:183-185`).
- One opt-in case for the real `opencode` verify path.
- Custom overlay feature (`docs/requirements/features/custom-llm.md`):
  `setup.sh link` linking the standalone `../custom_llm` prompt and skills, and
  `render-configs.py` appending the overlay prompt to the Codex
  `developer_instructions`. Cases T-0200…T-0217.

## Should-have

- Keep-on-failure sandbox with `KEEP_SANDBOX=1`.
- Per-case timing not asserted; the whole suite stays under 60 s on a laptop.

## Out of scope

| Not covered | Reason |
| --- | --- |
| Unit tests of internal functions | The decision is black-box end-to-end (ADR-0001). Internals are exercised through the CLI. |
| Real `ollama pull` | Multi-gigabyte network transfer; the fake records the argv instead. |
| Running under a real bash 3.2 binary | No macOS runner in this repo; a static construct check substitutes (ADR-0001, RISK-0004). |
| CI wiring | The repo has no `.github/` and no CI runner; the suite is run by hand. |
| Windows | The scripts are POSIX shell. |
| Refactoring the scripts for testability | Forbidden by REQ-TEST-018. |
| Testing the agents' runtime behaviour | The subject is the three scripts. |
| Populating `../custom_llm` | Setup creates the empty folder and `skills/` on the first `link`; the prompt and skill contents stay the user's. |
| Overlay agents, commands, or per-skill groups | The overlay carries `AGENTS.md` and `skills/` only (features/custom-llm.md). |
| Verifying that the tools actually load `LOCAL.md` | Native include behaviour is established from tool docs/binaries (ADR-0007); the suite asserts what setup installs. |

## Assumptions

| ID | Assumption |
| --- | --- |
| A-1 | `python3` is 3.11 or newer on the host (renderer needs `tomllib`). |
| A-2 | The host is Linux or macOS with POSIX symlinks. |
| A-3 | The subject under test is the working tree, including uncommitted edits and untracked tracked-directory files. |
| A-4 | The user's own host profiles (`hosts/*.jsonc`) are copied into the sandbox unchanged and carry no unexpanded `${NAME}` today (`hosts/nixlab.jsonc`, `hosts/ollama.jsonc`). A profile that references an unset variable makes tests that read all profiles fail loudly, not silently. |
| A-5 | `bash`, `python3`, `basename`, `dirname`, `readlink`, `mkdir`, `rm`, `mv`, `ln`, `cat` exist on the host; they are the only external commands `setup.sh` calls. `scripts/setup-ui.sh` calls none besides `bash` (and `bash` only for `setup.sh list-groups` and the composed command). |
| A-6 | opencode and Claude Code skip an unreadable include path; a symlink whose target is gone fails the read with ENOENT, which both treat the same as a missing file (researcher: opencode binary `readFileString` NotFound path; Claude Code memory loader `ENOENT` return). Loaded by the fixed `instructions` and `@` hooks in the general sources (ADR-0007). |

## Known product behaviour pinned, not fixed

- Under `--group`, every linked entry is filtered by group name; the opencode
  plugin `agent-identity` belongs to no group, so a group-selected link drops
  it (IF-0001a). The suite pins the observed behaviour in T-0080 and T-0081.
  Changing it is a product decision, out of scope here.
- `setup render` renders one tool per process: a failure in a later tool does
  not roll back an earlier tool's target (IF-0001, REQ-TEST-021).
- A failing `ollama pull` exits with `ollama`'s own status (IF-0001).
