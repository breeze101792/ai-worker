# Requirements

Every requirement is individually testable. Test IDs refer to
[../testing/cases.md](../testing/cases.md); the full mapping is in
[../testing/trace.md](../testing/trace.md).

## Suite properties

| ID | Requirement | Verified by |
| --- | --- | --- |
| REQ-TEST-001 | The suite runs with `python3 -m unittest discover tests` using Python 3.11+ stdlib and bash only. No third-party package, no network access. | T-0140; inspection |
| REQ-TEST-002 | Every case runs the real scripts against a throwaway copy of the working tree and a throwaway `HOME`. No case writes outside its sandbox. | T-0004 |
| REQ-TEST-003 | Before any command runs, the harness proves `HOME`, cwd, and every sandboxed path lie inside the sandbox, `PATH` consists of sandbox directories only, and an executable resolved for `ollama` or `opencode` is under `<sb>/bin` or absent. | T-0005, T-0006 |
| REQ-TEST-016 | `setup.sh` passes `bash -n` and contains none of the banned bash-4 constructs (`README.md:183-185`). | T-0140 to T-0143 |
| REQ-TEST-018 | The suite requires no edit to `setup.sh`, `scripts/render-configs.py`, or `scripts/sync-agents.py`. | inspection |
| REQ-TEST-019 | A failing case reports the command argv, cwd, exit code, stdout and stderr. When `KEEP_SANDBOX=1` and the case failed, the sandbox is kept and its path printed. | T-0008, T-0009 |
| REQ-TEST-020 | On the unmodified repository the suite passes with zero failures; the clean-baseline cases exit 0. | T-0001 to T-0003 |

## Coverage

| ID | Requirement | Verified by |
| --- | --- | --- |
| REQ-TEST-004 | `pull`, `render`, `link`, `list-groups`, `sync` (check, apply, audit, list), `all`, and `help` each run end to end through `bash setup.sh`; `render-configs.py` and `sync-agents.py` are also exercised through their own CLI entry points. | T-0020 to T-0022, T-0030, T-0031, T-0034, T-0062, T-0063, T-0065, T-0069, T-0070 to T-0074, T-0089 to T-0091, T-0093, T-0094, T-0103, T-0105, T-0116, T-0130, T-0132 |
| REQ-TEST-005 | Every exit status a command can produce is asserted at least once with its cause: 0, 1, 2, and the propagated exit status of `ollama` and of a missing helper. | T-0010, T-0015, T-0024, T-0033, T-0035, T-0036, T-0037, T-0045, T-0118 |
| REQ-TEST-006 | `--dry-run`, `--check`, `--check` with `--dry-run`, `--host N`, `--host=N`, `--host none`, `HOST_PROFILE`, `--group`, `--group=N`, `SKILL_GROUP`, `--tool`, `--all`, `--verify`, `--backup-if-foreign`, and the two `sync --dry-run` rewrite forms are each exercised. | T-0011 to T-0014, T-0016 to T-0018, T-0023, T-0032, T-0043, T-0046, T-0064, T-0080 to T-0086, T-0104, T-0108, T-0109, T-0117, T-0119 |
| REQ-TEST-007 | Every read-only mode leaves the sandbox tree identical: paths, kinds, modes, sizes, content hashes, and modification times. | T-0007, T-0019, T-0023, T-0032, T-0044, T-0046, T-0087, T-0092, T-0100, T-0102, T-0119, T-0121, T-0131 |
| REQ-TEST-008 | A second identical `link` and a second identical `render` change nothing and exit 0. | T-0061, T-0075 |

## Behaviour under test

| ID | Requirement | Verified by |
| --- | --- | --- |
| REQ-TEST-009 | Any compose, validate, or verify failure blocks install: the failing command exits 2, the failing tool writes no target, and no backup is made. That covers an unparseable source, a config the binary rejects, fails to load, or marks `kind=invalid`, and `--verify` naming a non-opencode tool. A `kind=unsupported` diagnostic does not block. A missing binary warns and installs. | T-0051, T-0056 to T-0060, T-0067, T-0088 |
| REQ-TEST-010 | A hostless render over a target generated from a host profile exits 2 and writes nothing. `--host none` downgrades deliberately. A host render round-trips. | T-0041 to T-0043 |
| REQ-TEST-011 | A foreign regular target is renamed `.bak` with `--backup-if-foreign`; without it the target is overwritten with no backup. The next foreign install is `.bak.1`, then `.bak.2`; an existing backup is never overwritten; a generated target gets no backup; a symlink target is replaced by a regular file and its referent is untouched. Link destinations follow the rules in IF-0001a. | T-0052 to T-0055, T-0068, T-0076 to T-0079, T-0095, T-0096 |
| REQ-TEST-012 | Installed `opencode` and `claude` configs have mode 0600; `codex` has 0644. | T-0040 |
| REQ-TEST-013 | `--check` and `--dry-run` diff output masks credential values by key name and by value shape (`sk-`, `Bearer `, `ghp_`, `xox`); the installed file keeps the real value. | T-0047 |
| REQ-TEST-014 | `sync audit` and `setup sync` exit 1 on a foreign frontmatter key in a mirror, a `model` key, and a host-profile model ID in any audited file. Advisory findings print `warn` from `audit` and `review` from `check`, and do not change the exit code. A post-apply audit failure exits 1; `--dry-run` skips the audit and exits 0. | T-0110 to T-0115, T-0120, T-0121 |
| REQ-TEST-015 | `${NAME}` in a host profile expands when set, including nested values. When unset or empty the command exits 2 naming the profile, the key path, and the variable, and installs nothing. | T-0048, T-0049, T-0050 |
| REQ-TEST-017 | A case gated on `RUN_REAL_VERIFY=1` runs the real `opencode` binary against a scratch XDG tree. The default run skips it and reports the skip. | T-0150 |
| REQ-TEST-021 | `setup render` renders one tool per process in the order opencode, claude, codex: a failure in one tool leaves earlier tools installed, later tools untouched, and the failing tool's target unwritten. | T-0051, T-0066 |
