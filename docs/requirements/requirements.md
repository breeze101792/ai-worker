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
| REQ-TEST-022 | The sandbox copy excludes `.ui-state` at the repo root, so a remembered selection in a developer's working tree never seeds a case; a nested `.ui-state` is still copied. | T-0004 |

## Interactive setup front end (`setup.sh ui`, MOD-0004)

| ID | Requirement | Verified by |
| --- | --- | --- |
| REQ-UI-001 | `setup ui` without a terminal on stdin or stdout, or with `TERM=dumb`, prints `ui needs a terminal` and exits 1, writing nothing. | T-0160 |
| REQ-UI-002 | `setup ui --print-plan` prints one `bash <repo>/setup.sh …` line per selectable mode, in mode order, needing no TTY; executing a printed line has the IF-0001 effect of that mode and its exit code. The run screen executes the same list. | T-0161, T-0165 |
| REQ-UI-003 | Every composed line names the host explicitly: `--host <name>` or `--host none`. With host `none`, `pull` and `full` are not offered or printed. | T-0162 |
| REQ-UI-004 | `--group` is composed only for a strict subset of groups, in `list-groups` order regardless of seed order; all groups composed means the flag is omitted. Executing that line links exactly the selected groups. | T-0163, T-0171, T-0172 |
| REQ-UI-005 | A `--host` or `--group` seed that names a missing host, an unknown group, or an empty value exits 1, naming the bad value, and writes nothing. A composed word outside the charset, or a failed `list-groups`, exits 2. | T-0164, T-0170 |
| REQ-UI-006 | `--dry-run` appears on every composed line except `check`; executing the dry-run plan writes nothing and pulls nothing. | T-0166 |
| REQ-UI-007 | The tool names the UI offers equal the `Available:` list in `setup.sh help`. | T-0167 |
| REQ-UI-008 | `scripts/setup-ui.sh` passes `bash -n` and contains none of the MOD-0003 banned constructs; it calls no external command. | T-0168 |
| REQ-UI-009 | `--host`/`HOST_PROFILE` and `--group`/`SKILL_GROUP` seed the initial selection; the flag wins over the environment, and the interactive screen starts from the same seed `--print-plan` uses. | T-0169 |
| REQ-UI-010 | `setup.sh` with no arguments at all runs `ui` when stdin and stdout are both a terminal, and `all` otherwise, so a pipeline, a redirect, or a flags-only run keeps the old behaviour. | T-0180, T-0181 |
| REQ-UI-011 | The tool boxes start from detection: a tool is checked when `command -v <tool>` succeeds or its config directory (`~/.config/opencode`, `~/.claude`, `~/.codex`) exists; when none is detected every tool is checked. Detection writes nothing. | T-0182, T-0184, T-0185 |
| REQ-UI-012 | The default group selection is `core` alone when the group table has a `core` row, else the first group; the composed plan carries `--group core` accordingly. | T-0183 |
| REQ-UI-014 | The frame is painted in full at entry, on a mode change, on the review screen, and after a resize; every other change — in particular a cursor move — rewrites only the differing rows, with no clear. A `SIGWINCH` re-measures the terminal and repaints at the new size; a shrink below the minimum exits 1. An idle key-read tick only ends the blocked read so a pending `SIGWINCH` flag is seen; it never quits and sends no size probe. | T-0188, T-0189, T-0190, T-0191 |
| REQ-UI-013 | The screen fills the terminal with a double-line frame (width `COLUMNS`, height `LINES`, bottom border last) with a title bar, section rules, a hint bar, 16-colour SGR, `NO_COLOR` support, an ASCII glyph fallback, The size comes from a cursor-position report with an environment and 80x24 fallback; below 40 columns or 8 rows the UI exits 1. Strings and glyphs are fixed by `docs/ui/screens.md`. | T-0181, T-0186, T-0187; inspection |
| REQ-UI-015 | The UI remembers the last applied selection in `<repo>/.ui-state`, a `key=value` file with `host`, `tools`, and `groups`, listed in `.gitignore`. On launch a field from that file seeds the picker when neither the flag nor the environment supplies it: flag > env > state > default. `--print-plan` uses the same chain and writes nothing. | T-0218, T-0219, T-0227 |
| REQ-UI-016 | Reading the state file is fail-soft: a missing file, a malformed line, an unknown key, an empty value, or a field value that is not a known host, group, or tool drops that field to the existing default and never exits non-zero. A bad `--host`/`--group` flag or environment seed still exits 1. | T-0220, T-0221 |
| REQ-UI-017 | The state file is written after a run whose child exits 0, for modes `setup`, `render`, `pull`, and `full`, and never for `check`, a dry run, a failed run, or a quit. `setup` and `full` write `host`, `tools`, and `groups`; `render` and `pull` write `host` only; a field the run did not use keeps its previous value; a missing file is created. | T-0222, T-0223, T-0224, T-0225, T-0227, T-0229 |
| REQ-UI-018 | A state write that fails, a read-only repo, or `.ui-state` being a symlink, directory, or non-regular file is ignored silently — no stderr line — and the result line, the run's effects, and the UI exit code are unchanged. A symlinked `.ui-state` is not read. | T-0226 |
| REQ-UI-019 | `groups` is stored as `all` when every box is checked and as a comma list in `list-groups` order otherwise; `tools` is stored in `UI_TOOLS` order; a group added to the table after `groups=all` was stored is seeded checked. | T-0221, T-0228 |
| REQ-UI-020 | On Screen 1, `r` opens the review screen for the current selection from any row, the same path as `enter` on `Run`; the hint bar lists `r run`. On the review screen `r` is ignored. | T-0230 |

## Custom overlay (`../custom_llm`, REQ-OVL)

Spec: [features/custom-llm.md](features/custom-llm.md). Contract: IF-0005.

| ID | Requirement | Verified by |
| --- | --- | --- |
| REQ-OVL-001 | The overlay directory resolves `--custom-dir DIR` (renderer only) > `CUSTOM_LLM_DIR` when set and non-empty > `<repo>/../custom_llm`, normalised to an absolute path with no `..`. An absent directory is created empty, with only a `skills/` subdirectory, by `setup link`; `--dry-run` reports it and writes nothing, `render` never creates it, and a plain file at that path makes `link` exit 1 naming the path. `setup.sh` passes its resolved folder to the renderer as `--custom-dir`. | T-0200, T-0202, T-0211, T-0217 |
| REQ-OVL-002 | With `<overlay>/AGENTS.md` present, `setup link` creates `~/.config/opencode/LOCAL.md` and `~/.claude/LOCAL.md` symlinks to it; the general opencode config carries `"instructions": ["~/.config/opencode/LOCAL.md"]`; `claude/CLAUDE.md` ends with a line `@~/.claude/LOCAL.md`; the rendered Codex `developer_instructions` is the general value, one blank line, then the trimmed overlay text. Without `AGENTS.md`, no link is created and the Codex value equals the general value. | T-0201, T-0203, T-0204 |
| REQ-OVL-003 | Each `<overlay>/skills/<name>` directory is linked flat as `<name>` into `~/.config/opencode/skills`, `~/.claude/skills`, and `~/.agents/skills`, independent of `--group` and `SKILL_GROUP`. | T-0201, T-0205 |
| REQ-OVL-004 | A custom skill name equal to a shared repo skill, or for a selected tool equal to one of its own skills, makes `setup link` exit 1 with `Custom skill name collision: <name>`; the scan runs before anything is linked, so that run writes nothing and existing links stay as they were. | T-0206, T-0216 |
| REQ-OVL-005 | A symlink in a destination whose target lies under the overlay and whose source no longer exists (or the overlay directory is absent) is removed. Where the overlay creates no link, a real file or foreign symlink at the destination is untouched. Where it creates one, a real file or directory is moved to `<path>.bak` and a foreign symlink is replaced with no backup; foreign links and real files elsewhere are untouched. | T-0207, T-0208, T-0215 |
| REQ-OVL-006 | `setup link --dry-run` prints `Would …` lines for custom actions and writes nothing; a second identical `setup link` leaves the sandbox tree unchanged. | T-0209 |
| REQ-OVL-007 | The Codex overlay text is part of `--check` drift and the `--dry-run` diff, and is written as one valid TOML string value for any overlay content (quotes, backslashes, newlines). Editing `AGENTS.md` after a render makes `render --check` exit 1, and `render` installs the new text. `${NAME}` inside `AGENTS.md` is left literal. | T-0210, T-0213, T-0214 |
| REQ-OVL-008 | `setup all` links the overlay as `link` does, and an overlay present changes no config target. | T-0200, T-0201, T-0212 |
