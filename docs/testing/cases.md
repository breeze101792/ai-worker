# Test cases

Every case runs inside a fresh sandbox (`architecture/modules/harness.md`).
"Run" is the argv passed to `Sandbox.run`; `setup <args>` means
`["setup", <args>]` → `bash setup.sh <args>`, `render <args>` means
`["render", <args>]` → `python3 scripts/render-configs.py <args>`, `sync <args>`
means `["sync", <args>]` → `python3 scripts/sync-agents.py <args>`. `sb` is the
sandbox root; a path like `home/.claude/settings.json` is under `<sb>`.

`host` means the checked-in profile `nixlab`; `pull` list = whatever
`hosts/nixlab.jsonc` names. Every case that asserts a fake was *not* invoked
sets `FAKE_OLLAMA_LOG=sb/ollama.log` (an absolute sandbox path) and asserts the
file is absent; a single fake `ollama` call is recorded as `pull <model>`.

## A — harness self-tests and clean baseline (T-0001…T-0009)

| ID | REQ | Arrange | Run | Expect |
| --- | --- | --- | --- | --- |
| T-0001 | REQ-TEST-020 | pristine copy | `setup sync` | exit 0, stdout has no `drift` line |
| T-0002 | REQ-TEST-020 | pristine copy | `sync audit` | exit 0, "carries only its own tool's keys and no model" |
| T-0003 | REQ-TEST-020 | pristine copy | `setup list-groups` | exit 0; `core  9`, `web  2`, `nas  1`, `all  12`, members in group order |
| T-0004 | REQ-TEST-002, REQ-TEST-022 | after `create()` | inspect `repo/`; `harness._copy_ignore` at the repo root and in a nested directory with `.ui-state` in the name list | root `.git`, `.claude`, `.codex`, `.omx`, `.ui-state`, `docs`, `tests` and every `__pycache__` absent; `repo/codex/skills/docs` present; the filter returns `.ui-state` at the root and not in a nested directory |
| T-0005 | REQ-TEST-003 | env `HOME` set to the caller's home | `run(["setup", "help"])` | `HarnessError` before the process starts |
| T-0006 | REQ-TEST-003 | `run` with `PATH` containing `/usr/bin`; `read_text("../x")` | — | `HarnessError` both times |
| T-0007 | REQ-TEST-007 | snapshot; change one byte, change mode, touch a file, add a path, remove a path | `assert_unchanged` | fails naming each change; a no-op passes |
| T-0008 | REQ-TEST-019 | `run(["bash", "-c", "echo o; echo e >&2; exit 3"])` | `run` | `returncode == 3`, stdout/stderr captured, `cwd == repo` |
| T-0009 | REQ-TEST-019 | `close()`; `close(keep=True)` | inspect | first removes the dir; second keeps it and prints the path |

## B — argument parsing and selection (T-0010…T-0024)

| ID | REQ | Arrange | Run | Expect |
| --- | --- | --- | --- | --- |
| T-0010 | REQ-TEST-005 | — | `setup bogus` | exit 1, "Unknown argument" |
| T-0011 | REQ-TEST-006 | — | `setup link --check` | exit 1, "--check is only valid with render" |
| T-0012 | REQ-TEST-006 | — | `setup render --host nixlab --host ollama` | exit 1 |
| T-0013 | REQ-TEST-006 | — | `setup render --host` | exit 1, "--host needs a value" |
| T-0014 | REQ-TEST-006 | — | `setup link --group core --group web`; `setup link --group` | exit 1 each |
| T-0015 | REQ-TEST-005 | — | `setup render --host nope` | exit 1, names `hosts/nope.jsonc` |
| T-0016 | REQ-TEST-006 | two sandboxes | `setup render --host nixlab` vs `setup render --host=nixlab` | same exit, same installed bytes |
| T-0017 | REQ-TEST-006 | `HOST_PROFILE=nixlab` | `setup render`; then same sandbox `setup render --host ollama` | first installs the nixlab config; second installs the ollama config (flag wins) |
| T-0018 | REQ-TEST-006 | `SKILL_GROUP=web` | `setup link`; fresh sandbox: `setup link --group core` | env selects web members; the flag selects core members |
| T-0019 | REQ-TEST-007 | — | `setup help` | exit 0, usage text, `assert_unchanged` |
| T-0020 | REQ-TEST-004 | — | `setup` (no command) | exit 0; same effects as `all` (opencode linked) |
| T-0021 | REQ-TEST-004 | — | `setup link foo` | exit 1, "Unknown tool" |
| T-0022 | REQ-TEST-004 | — | `setup list-groups --host nope`; `setup help --host nope` | exit 0 both; host not resolved |
| T-0023 | REQ-TEST-006 | after T-0045 (drift) | `setup render --host nixlab --dry-run --check` | exit 1 (`--check` wins over `--dry-run`), `assert_unchanged` |
| T-0024 | REQ-TEST-005 | — | `setup sync --host nope` | exit 2 (everything after `sync` goes to the helper, which rejects `--host`) |

## C — pull (T-0030…T-0037)

| ID | REQ | Arrange | Run | Expect |
| --- | --- | --- | --- | --- |
| T-0030 | REQ-TEST-004 | `FAKE_OLLAMA_LOG=sb/ollama.log` | `setup pull --host nixlab` | exit 0; log lines are `pull <model>` for each entry of `pull`, in order; no target written |
| T-0031 | REQ-TEST-004 | `FAKE_OLLAMA_LOG` set | `setup pull` | exit 0, "nothing to pull", log absent |
| T-0032 | REQ-TEST-007 | `FAKE_OLLAMA_LOG` set | `setup pull --host nixlab --dry-run` | exit 0, `Would pull:` per model, log absent, `assert_unchanged` |
| T-0033 | REQ-TEST-005 | sandbox without the `ollama` fake | `setup pull --host nixlab` | exit 1, message names `ollama` and `PATH` |
| T-0034 | REQ-TEST-004 | profile `hosts/empty.jsonc` with no `pull`; `FAKE_OLLAMA_LOG` set | `setup pull --host empty` | exit 0, log absent |
| T-0035 | REQ-TEST-005 | `FAKE_OLLAMA_FAIL=7` | `setup all --host nixlab` | exit 7 (the fake's own status); `link` never runs — no target written |
| T-0036 | REQ-TEST-005 | profile `hosts/bad.jsonc` with key `"bogus": 1` | `setup pull --host bad` | exit 1, "Cannot read the pull entries" |
| T-0037 | REQ-TEST-005 | remove `repo/scripts/render-configs.py` | `setup pull --host nixlab`; `setup render` | exit 1 each, "Render helper not found" |

## D — render and `render-configs.py` (T-0040…T-0069)

| ID | REQ | Arrange | Run | Expect |
| --- | --- | --- | --- | --- |
| T-0040 | REQ-TEST-012 | fresh `home` | `setup render --host nixlab` | exit 0; three targets; modes `0600`, `0600`, `0644`; marker on opencode/codex first line, `_generated` in claude; provider present |
| T-0041 | REQ-TEST-010 | fresh `home` | `setup render` | exit 0; parse each target: no `provider` key in opencode, no `model_providers` table in codex, no host `env` keys in claude |
| T-0042 | REQ-TEST-010 | after T-0040 | `setup render` | exit 2; targets byte-identical; no `.bak` |
| T-0043 | REQ-TEST-010 | after T-0040 | `setup render --host none` | exit 0; provider gone from parsed opencode config; no `.bak` (target was generated) |
| T-0044 | REQ-TEST-007 | after T-0040 | `setup render --host nixlab --check` | exit 0, "up to date", `assert_unchanged` |
| T-0045 | REQ-TEST-005 | after T-0040; add a key to `repo/opencode/opencode.jsonc` | `setup render --host nixlab --check` | exit 1, diff printed, `assert_unchanged` |
| T-0046 | REQ-TEST-007 | after T-0040; same edit | `setup render --host nixlab --dry-run` | exit 0, diff printed, `assert_unchanged` |
| T-0047 | REQ-TEST-013 | profile `hosts/sec.jsonc`: `claude.env.ANTHROPIC_AUTH_TOKEN = "sk-test-SECRET123"`, `claude.env.EXTRA = "sk-test-SECRET456"`; fresh `home` | `setup render --host sec --dry-run`; then `setup render --host sec` | stdout shows `"***"` for both values and contains neither `SECRET123` nor `SECRET456`; installed file contains both real values |
| T-0048 | REQ-TEST-015 | profile `hosts/env.jsonc`: `opencode.model = "${TEST_MODEL}"`, nested `opencode.provider.ollama.options.baseURL = "${TEST_URL}"` | set both → `setup render --host env`; unset one; set to empty `""` | set: both values present. unset: exit 2, names profile, key path, variable, nothing written. empty: same exit 2 |
| T-0049 | REQ-TEST-015 | `hosts/bad.jsonc` with key `"bogus": 1` | `setup render --host bad` | exit 2, message names `bogus` |
| T-0050 | REQ-TEST-015 | `hosts/broken.jsonc` truncated JSONC | `setup render --host broken` | exit 2, `assert_unchanged` |
| T-0051 | REQ-TEST-009 | corrupt `repo/opencode/opencode.jsonc` (first tool) | `setup render --host nixlab` | exit 2; no target written at all |
| T-0052 | REQ-TEST-011 | pre-write foreign `home/.claude/settings.json` `{"mine":true}` | `setup render --host nixlab` | exit 0; `.bak` contains the original; target is generated |
| T-0053 | REQ-TEST-011 | T-0052, then make target foreign again | `setup render --host nixlab` | `.bak` unchanged; `.bak.1` is the newer original |
| T-0054 | REQ-TEST-011 | pre-create `.bak` and `.bak.1` plus a foreign target | `setup render --host nixlab` | new backup is `.bak.2`; earlier two untouched |
| T-0055 | REQ-TEST-011 | target is a symlink to `home/elsewhere.json` | `setup render --host nixlab` | target is a regular file; `home/elsewhere.json` unchanged |
| T-0056 | REQ-TEST-009 | `FAKE_OPENCODE_MODE=fail` | `setup render --host nixlab` | exit 2, no target written, no `.bak` |
| T-0057 | REQ-TEST-009 | `FAKE_OPENCODE_MODE=noread` | `setup render --host nixlab` | exit 2, "did not load" |
| T-0058 | REQ-TEST-009 | `FAKE_OPENCODE_MODE=invalid` | `setup render --host nixlab` | exit 2, "rejected part of the composed config" |
| T-0059 | REQ-TEST-009 | `FAKE_OPENCODE_MODE=unsupported` | `setup render --host nixlab` | exit 0, targets installed |
| T-0060 | REQ-TEST-009 | sandbox without the `opencode` fake | `setup render --host nixlab` | exit 0; stderr says the config was not verified; targets installed |
| T-0061 | REQ-TEST-008 | after T-0040; snapshot | `setup render --host nixlab` | exit 0, `assert_unchanged` (mtime unchanged) |
| T-0062 | REQ-TEST-004 | fresh `home` | `render --host nixlab codex` | exit 0; only `home/.codex/config.toml` exists |
| T-0063 | REQ-TEST-004 | — | `render --print-target claude`; `render --print-marker claude` | prints `<sb>/home/.claude/settings.json`; prints the `_generated` marker |
| T-0064 | REQ-TEST-006 | after T-0045 (drift) | `render --host nixlab --verify` | exit 0, "verified", `assert_unchanged` (installs nothing) |
| T-0065 | REQ-TEST-004 | — | `render bogus`; `render --host nope` | exit 2 each, error on stderr |
| T-0066 | REQ-TEST-021 | corrupt `repo/claude/settings.json` (second tool) | `setup render --host nixlab` | exit 2; opencode target installed; claude and codex targets absent |
| T-0067 | REQ-TEST-009 | — | `render --host nixlab --verify claude` | exit 2 (`--verify` needs the opencode target) |
| T-0068 | REQ-TEST-011 | foreign `home/codex/config.toml`; no `--backup-if-foreign` | `render --host nixlab codex` | exit 0; target overwritten; no `.bak` |
| T-0069 | REQ-TEST-004 | fresh `home` | `render --repo <sb>/repo --host nixlab codex` | exit 0; same result as without `--repo` |

## E — link and list-groups (T-0070…T-0096)

| ID | REQ | Arrange | Run | Expect |
| --- | --- | --- | --- | --- |
| T-0070 | REQ-TEST-004 | fresh `home` | `setup link` | exit 0; `~/.config/opencode/{AGENTS.md,agents,skills,commands,plugins}` links + `opencode.jsonc`; `home/.claude`, `home/.codex` absent |
| T-0071 | REQ-TEST-004 | fresh `home` | `setup link claude,codex --host nixlab` | claude and codex trees exist; `home/.config/opencode` absent |
| T-0072 | REQ-TEST-004 | as T-0070 | harness `readlink` on each link under `home/.config/opencode` | every link resolves into `<sb>/repo`, never the real repo |
| T-0073 | REQ-TEST-004 | fresh `home` | `setup link` | `home/.config/opencode/skills` has 5 links, one per shared skill, flat |
| T-0074 | REQ-TEST-004 | fresh `home` | `setup link codex` | `home/.agents/skills` has 10 links: 5 shared + `design docs hire implement testarch` |
| T-0075 | REQ-TEST-008 | after T-0070; snapshot | `setup link` | exit 0, `assert_unchanged` |
| T-0076 | REQ-TEST-011 | symlink `home/.config/opencode/AGENTS.md` → `/tmp/elsewhere` | `setup link` | replaced with link to repo, no `.bak` |
| T-0077 | REQ-TEST-011 | real file at `home/.config/opencode/AGENTS.md` | `setup link` | moved to `.bak`, link created |
| T-0078 | REQ-TEST-011 | `home/.config/opencode/skills` is a symlink to repo `skills/` | `setup link` | becomes a real dir with per-entry links |
| T-0079 | REQ-TEST-011 | real file at `home/.config/opencode/skills/staffing` | `setup link` | moved to `staffing.bak`, link to repo skill |
| T-0080 | REQ-TEST-006 | fresh `home` | `setup link --group core` | 3 core skills + 6 core commands linked; `webapp-design`, `webapp`, `private-search` absent; `home/.config/opencode/plugins/agent-identity.ts` absent (plugin is in no group) |
| T-0081 | REQ-TEST-006 | full link, then add foreign `local.md` in the skills dir | `setup link --group core` | web and nas links and the plugin link removed; `local.md` kept |
| T-0082 | REQ-TEST-006 | fresh `home` each | `--group web`; `--group nas`; `--group core,web`; `--group=web` | exit 0, membership matches `list-groups` |
| T-0084 | REQ-TEST-006 | — | `setup link --group all,web` | exit 1, "cannot be combined" |
| T-0085 | REQ-TEST-006 | — | `setup link --group bogus` | exit 1, lists available groups |
| T-0086 | REQ-TEST-006 | — | `setup link --group ""` | exit 1, "Empty skill group name" |
| T-0087 | REQ-TEST-007 | fresh `home` | `setup link --dry-run` | exit 0, "Would …" lines, `assert_unchanged` |
| T-0088 | REQ-TEST-009 | `FAKE_OPENCODE_MODE=fail` | `setup link` | exit 2; no opencode link created (render runs first) |
| T-0089 | REQ-TEST-004 | delete `repo/claude/commands` | `setup link claude` | exit 2, "Source not found for claude"; claude config and agents linked, commands dir absent |
| T-0090 | REQ-TEST-004 | add `repo/codex/skills/staffing` | `setup link codex` | exit 1, "Skill name collision" |
| T-0091 | REQ-TEST-004 | add `repo/codex/skills/orphan` | `setup link codex` | exit 1, "in no group" |
| T-0092 | REQ-TEST-007 | — | `setup list-groups` | exit 0, `assert_unchanged` |
| T-0093 | REQ-TEST-004 | delete `repo/claude/agents` | `setup link claude` | exit 0; the source dir is created in the repo copy and linked |
| T-0094 | REQ-TEST-004 | delete `repo/claude/CLAUDE.md` | `setup link claude` | exit 2, "Source not found" |
| T-0095 | REQ-TEST-011 | real file at `home/.config/opencode/skills` | `setup link` | file moved to `skills.bak`; real dir with links |
| T-0096 | REQ-TEST-011 | ghost symlink `home/.config/opencode/skills/ghost` → `<sb>/repo/skills/core/ghost` (absent) | `setup link` | ghost link removed |

## F — sync (T-0100…T-0121)

| ID | REQ | Arrange | Run | Expect |
| --- | --- | --- | --- | --- |
| T-0100 | REQ-TEST-007 | pristine copy | `sync list` | exit 0; header + one row per source agent; `build`, `design`, `plan` show `missing` in both columns, every other agent `ok`; `assert_unchanged` |
| T-0101 | REQ-TEST-005 | append a line to `repo/claude/agents/code-reviewer.md` body | `setup sync`; then `sync check code-reviewer` | exit 1 both, names `code-reviewer`, `claude`, field `body` |
| T-0102 | REQ-TEST-007 | as T-0101 | `sync apply code-reviewer --dry-run` | exit 0, diff shown, `assert_unchanged` |
| T-0103 | REQ-TEST-004 | as T-0101 | `sync apply code-reviewer` | exit 0, "clean"; claude mirror body equals source |
| T-0104 | REQ-TEST-006 | drift both mirrors of `code-reviewer` | `sync apply code-reviewer --tool claude` | claude fixed; codex still drifted |
| T-0105 | REQ-TEST-004 | drift one agent | `sync apply --all` | exit 0; warning about `--all` printed |
| T-0106 | REQ-TEST-005 | — | `sync apply` | exit 2, "name at least one agent" |
| T-0107 | REQ-TEST-005 | — | `sync apply bogus` | exit 2, "unknown agent" |
| T-0108 | REQ-TEST-006 | — | `sync --tool claude check` | exit 2 (argparse usage) |
| T-0109 | REQ-TEST-006 | drift claude mirror only | `sync check code-reviewer --tool codex` | exit 0 (codex only checked) |
| T-0110 | REQ-TEST-014 | add `mode: primary` in `repo/claude/agents/code-reviewer.md` frontmatter | `sync audit`; `setup sync` | exit 1 both, "foreign key: `mode`" |
| T-0111 | REQ-TEST-014 | add `model = "x"` as a top-level key above the first table of `repo/codex/agents/code-reviewer.toml` | `sync audit` | exit 1, "`model` key" |
| T-0112 | REQ-TEST-014 | take a model ID from the copied `hosts/*.jsonc`; append it to `repo/opencode/agents/code-reviewer.md` body | `sync audit` | exit 1, "model: `<id>` is a host model ID" |
| T-0113 | REQ-TEST-014 | insert "`task` tool" inside the `developer_instructions = """…"""` block of `repo/codex/agents/code-reviewer.toml` | `sync audit` | exit 0, status `warn` for `codex` |
| T-0114 | REQ-TEST-014 | add `repo/hosts/broken.jsonc` with invalid JSON | `sync audit` | exit 2, error names the profile |
| T-0115 | REQ-TEST-014 | delete `repo/hosts/` | `sync audit` | exit 2, "no host profiles to audit against" |
| T-0116 | REQ-TEST-004 | drift `code-reviewer` body; note `tools:` line in claude mirror, `name` in codex TOML | `sync apply code-reviewer` | both non-description frontmatter values unchanged |
| T-0117 | REQ-TEST-006 | drift codex mirror only | `sync check --tool claude` | exit 0 |
| T-0118 | REQ-TEST-005 | delete `repo/scripts/sync-agents.py` | `setup sync` | exit 1, "Sync helper not found" |
| T-0119 | REQ-TEST-007 | drift `code-reviewer`; `FAKE_*` unset | `setup sync --dry-run apply code-reviewer`; fresh sandbox `setup --dry-run sync apply code-reviewer` | exit 0 each, diff shown, `assert_unchanged` |
| T-0120 | REQ-TEST-014 | add `mode: primary` to the claude mirror of `code-reviewer` | `setup sync apply code-reviewer` | exit 1 (post-apply audit fails); mirror body still updated |
| T-0121 | REQ-TEST-014 | same as T-0120 | `setup sync apply code-reviewer --dry-run` | exit 0, no audit runs, `assert_unchanged` |

## G — all (T-0130…T-0132)

| ID | REQ | Arrange | Run | Expect |
| --- | --- | --- | --- | --- |
| T-0130 | REQ-TEST-004 | `FAKE_OLLAMA_LOG=sb/ollama.log` | `setup all --host nixlab` | exit 0; log lines `pull <model>` equal the `pull` list; opencode linked and config installed |
| T-0131 | REQ-TEST-007 | fresh `home`; `FAKE_OLLAMA_LOG` set | `setup all --host nixlab --dry-run` | exit 0, log absent, `assert_unchanged` |
| T-0132 | REQ-TEST-004 | fresh `home`; `FAKE_OLLAMA_LOG` set | `setup all` | exit 0, log absent, opencode linked |

## H — bash 3.2 compatibility (T-0140…T-0143)

Static checks read the checked-in `setup.sh` through `compat.py`; the one
sanctioned exemption from the sandbox rule (`architecture/overview.md`).

| ID | REQ | Arrange | Run | Expect |
| --- | --- | --- | --- | --- |
| T-0140 | REQ-TEST-016 | — | `bash -n setup.sh` in a sandbox | exit 0 |
| T-0141 | REQ-TEST-016 | read the checked-in `setup.sh` | `compat.violations(text)` | `[]` |
| T-0142 | REQ-TEST-016 | one fixture per MOD-0003 rule, plus a comment naming each | `compat.violations` | each fixture reported with its line; comment-only and empty text clean |
| T-0143 | REQ-TEST-016 | read line 1 of `setup.sh` | — | `#!/usr/bin/env bash` |

## I — real binary, opt-in (T-0150)

| ID | REQ | Arrange | Run | Expect |
| --- | --- | --- | --- | --- |
| T-0150 | REQ-TEST-017 | `RUN_REAL_VERIFY=1`; host `opencode` resolved via `shutil.which`; sandbox created with that binary symlinked to `sb/bin/opencode` and the host `PATH` appended after `sb/bin` (the sanctioned guard exception) | `render --host nixlab --verify` | exit 0, "verified", `assert_unchanged`. No variable: skip naming `RUN_REAL_VERIFY`. Variable set, no host binary: skip |

## J — `ui` front end (T-0160…T-0169)

The interactive path needs a pty and is not driven here (ADR-0006). These
cases cover the contract of `setup.sh ui` and the composed plan, and each
dumped plan line is executed in the sandbox.

| ID | REQ | Arrange | Run | Expect |
| --- | --- | --- | --- | --- |
| T-0160 | REQ-UI-001 | no TTY (default sandbox stdio); `TERM=dumb` and `TERM=xterm` both | `setup ui` | exit 1, stderr `ui needs a terminal`, `assert_unchanged` |
| T-0161 | REQ-UI-002 | `FAKE_OLLAMA_LOG=sb/ollama.log`; `HOST_PROFILE=nixlab` | `setup ui --print-plan`, then run every printed line in a fresh sandbox | 5 lines in mode order (setup, render, pull, full, check); every comma-separated part of every word matches `^[A-Za-z0-9._-]+$`; executing each gives the IF-0001 effect of its mode and exit 0 (check: 0 with fresh targets) |
| T-0162 | REQ-UI-003 | fresh sandbox, no host seeded | `setup ui --print-plan` | every printed line carries `--host none`; `pull` and `full` lines absent |
| T-0163 | REQ-UI-004 | `SKILL_GROUP=core`; `HOST_PROFILE=nixlab` | `setup ui --print-plan`, then execute the `setup` line | line contains `--group core`; execution links core members and removes a previously linked `web` member |
| T-0164 | REQ-UI-005 | — | `setup ui --host nope --print-plan`; `setup ui --group nope --print-plan` | exit 1 each, message names the bad value, `assert_unchanged` |
| T-0165 | REQ-UI-002 | `HOST_PROFILE=nixlab`; drift the installed opencode target after a render | `setup ui --print-plan`, execute the `check` line | line is `render --check --host nixlab`; execution exits 1 |
| T-0166 | REQ-UI-006 | `HOST_PROFILE=nixlab`; `FAKE_OLLAMA_LOG` set | `setup ui --print-plan --dry-run`, then execute every printed line | every line except `check` ends with `--dry-run`; nothing written, no pull |
| T-0167 | REQ-UI-007 | read `setup.sh help`; create all three config directories under `home` so detection yields the full set | compare its `Available: claude, opencode, codex` set with the tools appearing in the plan | equal sets |
| T-0168 | REQ-UI-008 | read checked-in `scripts/setup-ui.sh`; fixtures for every MOD-0003 rule, including `fractional read -t` and `realpath` | `bash -n` in a sandbox; `compat.violations` | exit 0; `[]` for the script, and each fixture reported once with its label |
| T-0169 | REQ-UI-009 | — | `setup ui --host nixlab --print-plan` (flag, not env) | plan lines carry `--host nixlab`; executing the `setup` line links and renders as IF-0001 |
| T-0170 | REQ-UI-005 | `repo/hosts/a b.jsonc` with the stem as `HOST_PROFILE`; a second sandbox whose `repo/setup.sh` is a shim that fails `list-groups` with exit 3 | `setup ui --print-plan` in each | exit 2, stderr `Invalid plan word: a b` / the shim's stderr plus `list-groups failed; cannot build the group table`; tree unchanged |
| T-0171 | REQ-UI-004 | `HOST_PROFILE=nixlab` | `setup ui --group nas,core --print-plan`, then execute the `setup` line | the composed word is `--group core,nas` (canonical order); execution links exactly the core and nas members |
| T-0172 | REQ-UI-004 | `HOST_PROFILE=nixlab` | `setup ui --group core,web,nas --print-plan`, then execute the `setup` line | no line contains `--group`; execution links every shared skill |

## K — default entry, detection, and defaults (T-0180…T-0191)

| ID | REQ | Arrange | Run | Expect |
| --- | --- | --- | --- | --- |
| T-0180 | REQ-UI-010 | piped stdio (no TTY), `FAKE_OLLAMA_LOG` set | `setup` (no command) | runs `all`: models pulled, opencode linked, exit 0 — unchanged from before the UI existed |
| T-0181 | REQ-UI-010 | a pty pair as stdin/stdout created with the stdlib `pty` module, window 100x40 via `TIOCSWINSZ`, `TERM=xterm`, fresh `home`, `FAKE_OLLAMA_LOG` set | `setup` (no command), then write `q` to the pty | exit 0; the frame fills the terminal: every painted line is exactly `COLUMNS` wide, painted rows == `LINES`, first line is the top border and last line the bottom border (`╔…╗`/`╚…╝` under a UTF-8 locale, `+` under `LC_ALL=C`); contains no `[INFO]  Linked`; the tree is unchanged — the UI ran, not `all` |
| T-0182 | REQ-UI-011 | `home/.claude/` exists, no other probe; `HOST_PROFILE=nixlab` | `setup ui --print-plan` | the `setup` and `full` lines name only `claude`; the opencode config target is not written when that line executes |
| T-0183 | REQ-UI-012 | `HOST_PROFILE=nixlab`; no `SKILL_GROUP` | `setup ui --print-plan` | `setup` and `full` carry `--group core`; `render`/`pull`/`check` carry no `--group` |
| T-0184 | REQ-UI-011 | an `opencode` fake on `PATH` only, empty `home`; then the same with `home/.config/opencode/` instead | `setup ui --print-plan` in each | both name `opencode` alone: the binary probe and the config-directory probe each count as detected |
| T-0185 | REQ-UI-011 | `fakes=()` and an empty `home`, so the probe finds nothing | `setup ui --print-plan` with `HOST_PROFILE=nixlab` | the `setup` and `full` lines name all three tools; nothing was probed onto disk |
| T-0186 | REQ-UI-013 | pty window 20x40, `TERM=xterm` | `setup` (no command) | exit 1, stderr `ui needs at least 40 columns (have 20)`, no frame painted, tree unchanged |
| T-0187 | REQ-UI-013 | pty window 80x7, `TERM=xterm` | `setup` (no command) | exit 1, stderr `ui needs at least 8 rows (have 7)`, no frame painted, tree unchanged |
| T-0188 | REQ-UI-014 | pty window 100x40; screen emulator over the byte stream | `setup`, then `j`, then `q` | after the first frame there is no `\e[H\e[J`; exactly two `\e[<row>;1H` writes, at the old and new cursor rows; the emulated screen is a full frame with the marker one row lower and all other rows byte-identical |
| T-0189 | REQ-UI-014 | pty window 80x24 | `setup`, resize to 100x40 (ioctl + `SIGWINCH`), then `q` | the first frame is 24x80; after the resize a full `\e[H\e[J` repaint occurs and the final screen is 40 rows of 100 columns with intact borders |
| T-0190 | REQ-UI-014 | pty window 80x24 | `setup`, resize to 30x10 (ioctl + `SIGWINCH`) | exit 1, stderr `ui needs at least 40 columns (have 30)`, no frame painted after the resize, tree unchanged |
| T-0191 | REQ-UI-014 | pty window 100x40, `TERM=xterm`, UTF-8 locale | `setup`, idle for 2.5 s (two key-read ticks, no key), then `q` | exit 0; the quit key is read after the idle wait, so the picker survived both ticks; the screen is still the full frame; tree unchanged |

## L — custom overlay (T-0200…T-0217)

Fixture "overlay" is `<sb>/custom_llm/AGENTS.md` plus skill dirs under
`<sb>/custom_llm/skills/`; the default location is `<repo>/../custom_llm`.
`LOCAL.md` is `home/.config/opencode/LOCAL.md` or `home/.claude/LOCAL.md`.

| ID | REQ | Arrange | Run | Expect |
| --- | --- | --- | --- | --- |
| T-0200 | REQ-OVL-001, REQ-OVL-008 | no `custom_llm/` in the sandbox | `setup link opencode,claude,codex --host nixlab --dry-run`, then the same without `--dry-run` | dry run exit 0 with `Would create custom overlay`, tree unchanged; real link exit 0, `custom_llm/skills` exists, `AGENTS.md` absent, no `LOCAL.md` under `home`, codex `developer_instructions` equals the general value |
| T-0201 | REQ-OVL-002, REQ-OVL-003, REQ-OVL-008 | `custom_llm/AGENTS.md`; `custom_llm/skills/one/SKILL.md`, `two/SKILL.md` | `setup link opencode,claude,codex --host nixlab` | exit 0; both `LOCAL.md` are symlinks to the absolute `<sb>/custom_llm/AGENTS.md` (no `..` in the link text); all three skill dirs carry `one` and `two` as symlinks to `<sb>/custom_llm/skills/{one,two}` beside the repo skill links |
| T-0202 | REQ-OVL-001 | real overlay `<sb>/overlay-real` with `AGENTS.md` text `ELSE`, reached through the symlink `<sb>/elsewhere`; `CUSTOM_LLM_DIR=<sb>/elsewhere` (absolute); no `custom_llm/` | `setup link opencode,codex --host nixlab`; then delete `overlay-real/AGENTS.md` and `setup link opencode` again | first: exit 0, `LOCAL.md` is an absolute link to `<sb>/overlay-real/AGENTS.md` with no `..`, rendered `config.toml` ends with `ELSE`; second: exit 0 and `LOCAL.md` removed (symlinked overlay resolved) |
| T-0203 | REQ-OVL-002 | overlay with `AGENTS.md` text `HOST-NOTE`; fresh `home` | `setup link opencode,claude,codex --host nixlab` | parsed `opencode.jsonc` `instructions` contains `~/.config/opencode/LOCAL.md`; `claude/CLAUDE.md` (read through the link) last non-empty line is `@~/.claude/LOCAL.md`; rendered `config.toml` `developer_instructions` starts with the general text, then one blank line, then `HOST-NOTE` |
| T-0204 | REQ-OVL-002 | overlay with `skills/one/SKILL.md` only | `setup link opencode,claude,codex --host nixlab` | exit 0; `one` linked in all three skill dirs; no `LOCAL.md`; codex `developer_instructions` equals the general value |
| T-0205 | REQ-OVL-003 | overlay with `skills/one/SKILL.md`; fresh `home` | `setup link --group core --host nixlab`; then add `AGENTS.md`, full `setup link`, then `setup link --group core`; fresh sandbox `SKILL_GROUP=web` `setup link claude` | `one` linked in the selected tools; repo web/nas links absent as under `--group core`; a group-selected run keeps the overlay `LOCAL.md` and `one` links it did not create |
| T-0206 | REQ-OVL-004 | overlay skills `one` and `staffing` (shared repo skill); second sandbox overlay skills `one` and `design` (Codex own skill); fresh `home` in both | `setup link opencode,codex --host nixlab` in the first; `setup link codex --host nixlab` in the second | exit 1 both, stderr `Custom skill name collision: staffing` / `design`; neither `one` nor the colliding name linked as a custom skill |
| T-0207 | REQ-OVL-005 | T-0201 linked; then remove `custom_llm/skills/two` and `custom_llm/AGENTS.md`; add foreign symlink `home/.claude/skills/mine.md` and real dir `home/.claude/skills/note` | `setup link opencode,claude,codex --host nixlab` | exit 0; `LOCAL.md` symlinks removed; `two` removed from all three skill dirs; `one` still linked; `mine.md` and `note` untouched |
| T-0208 | REQ-OVL-005 | overlay with `AGENTS.md` and `skills/one/SKILL.md`; real file at `home/.claude/skills/one`, foreign symlink `home/.claude/LOCAL.md` → `home/elsewhere.md` | `setup link claude --host nixlab` | exit 0; `one.bak` holds the real file, `one` is the overlay link; `LOCAL.md` is the overlay link, `home/elsewhere.md` unchanged, no `LOCAL.md.bak` |
| T-0209 | REQ-OVL-006 | overlay present; fresh `home`; snapshot; after the real link, remove `AGENTS.md` and one skill | `setup link opencode,claude,codex --host nixlab --dry-run`; then real link twice; then dry-run after the removals | dry runs exit 0 with `Would link` / `Would remove` lines naming the custom paths, `assert_unchanged` each time; second real link exit 0, `assert_unchanged` |
| T-0210 | REQ-OVL-007 | overlay with `AGENTS.md` `NOTE-A`; `home` rendered with `setup render --host nixlab`; append `NOTE-B` to `AGENTS.md`; snapshot | `setup render --host nixlab --check`; then `setup render --host nixlab --dry-run`; then `setup render --host nixlab` | check exit 1, masked diff contains `NOTE-B`; dry run exit 0, diff shown, `assert_unchanged`; install exit 0, `config.toml` contains `NOTE-A` and `NOTE-B` |
| T-0211 | REQ-OVL-001 | two overlays `a` (`AAA`) and `b` (`BBB`); `CUSTOM_LLM_DIR=<sb>/b` (absolute) | `render --host nixlab codex --custom-dir <sb>/a`; then without the flag, same env | first has `AAA` only; second has `BBB` only |
| T-0212 | REQ-OVL-008 | overlay present; `FAKE_OLLAMA_LOG` set | `setup all --host nixlab` | exit 0; opencode `LOCAL.md` link and custom skills linked as under `link`; `home/.codex` and `home/.claude` absent (default tool is opencode only) |
| T-0213 | REQ-OVL-007 | overlay `AGENTS.md` contains `${NOT_SET_ANYWHERE}` | `render --host nixlab codex` | exit 0; `developer_instructions` contains the literal `${NOT_SET_ANYWHERE}`; no unset-variable error |
| T-0214 | REQ-OVL-007 | overlay `AGENTS.md` is three lines containing a double quote and a backslash; `home` rendered without overlay first | `setup render --host nixlab`; then `setup render --host nixlab --check` | exit 0; `config.toml` parses with `tomllib`; its `developer_instructions` equals general text + `\n\n` + the exact overlay text; check exit 0 |
| T-0215 | REQ-OVL-005 | no `AGENTS.md`; real file at `home/.claude/LOCAL.md` and foreign symlink at `home/.config/opencode/LOCAL.md` → `home/elsewhere.md` | `setup link opencode,claude --host nixlab` | exit 0; both entries byte-identical to before; no `.bak` |
| T-0216 | REQ-OVL-004 | fresh `home` linked with overlay skill `one`; then add a repo shared skill named `one`; snapshot | `setup link opencode --host nixlab` | exit 1, stderr `Custom skill name collision: one`; the tree is unchanged, `home/.config/opencode/skills/one` still links to the overlay skill, and no `.bak` exists |
| T-0217 | REQ-OVL-001 | a plain file written at `custom_llm` | `setup link opencode --host nixlab` | exit 1, stderr `Custom overlay is not a directory: <path>`, the file's content unchanged |

## M — remembered UI selection and the `r` shortcut (T-0218…T-0230)

`repo/.ui-state` is the state file (IF-0006, MOD-0004). A pty case drives keys
as in T-0181: `Enter` opens the review screen, `Enter` runs, any key returns,
`q` quits; `Right` (`l`) cycles the Command row. The state file is read at
launch, so a case writes it before starting the pty.

| ID | REQ | Arrange | Run | Expect |
| --- | --- | --- | --- | --- |
| T-0218 | REQ-UI-015 | no `HOST_PROFILE`, no `SKILL_GROUP`; write `repo/.ui-state` = `host=nixlab`, `tools=claude`, `groups=web`; only `home/.claude` detected | `setup ui --print-plan`, then execute the `setup` line | every line carries `--host nixlab`; `setup`/`full` name `claude` and carry `--group web`; the executed line links claude's `web` members; `--print-plan` leaves the tree unchanged |
| T-0219 | REQ-UI-015 | state `host=nixlab`, `tools=claude`, `groups=web`; then `HOST_PROFILE=ollama`, `SKILL_GROUP=core`; then flags `--host nixlab --group nas` | `setup ui --print-plan` in each | state alone: nixlab / claude / web; with env: `--host ollama` and `--group core` (env beats state, tools still `claude`); with flags: `--host nixlab` and `--group nas` (flag beats env); `--print-plan` writes nothing in every run |
| T-0220 | REQ-UI-016 | state with a line with no `=`, `unknown=web`, `host=`, `host=ghost`, `tools=opencode,ghosttool`, `groups=ghostgroup`, `groups=all,core` | `setup ui --print-plan`; then with `--host nope` added | first: exit 0, plan equals a sandbox with no state file (host `none`, detection tools, `--group core`), tree unchanged, nothing on stderr; second: exit 1 naming `nope` (a flag seed is still fatal) |
| T-0221 | REQ-UI-016 | state `host=nixlab`, `tools=opencode,opencode`, `groups=web,ghost`; a second sandbox with `tools=codex,opencode`, `groups=all` | `setup ui --print-plan` in each | first: `--host nixlab`, tools `opencode` alone (duplicate collapsed), `--group core` (bad group field ignored, tools kept); second: tools `opencode,codex` (`UI_TOOLS` order), no `--group` (`all` valid) |
| T-0222 | REQ-UI-017 | pty; `setup ui --host nixlab --group web`; only `home/.claude` detected; no state file | keys Enter, Enter, any key, q | exit 0; link effect present; `repo/.ui-state` is exactly `host=nixlab`, `tools=claude`, `groups=web` (three lines, `key=value`) |
| T-0223 | REQ-UI-017 | pty; `setup ui --dry-run --host nixlab`; snapshot | keys Enter, Enter, any key, q | exit 0; `repo/.ui-state` absent; `assert_unchanged` |
| T-0224 | REQ-UI-017 | pty; `setup render --host nixlab` first, then `HOST_PROFILE=nixlab` with the UI; snapshot | keys Right, Enter, Enter, any key, q (mode `check`, clean tree) | exit 0; the check line exits 0; `repo/.ui-state` absent; `assert_unchanged` |
| T-0225 | REQ-UI-017 | pty; `setup ui --host nixlab`; remove `repo/scripts/render-configs.py`; second sandbox: `setup ui` and key q only | keys Enter, Enter, any key, q / q | first: the child exits 1, UI exit 0, `repo/.ui-state` absent; second: quit writes no state file |
| T-0226 | REQ-UI-018 | pty; `repo/.ui-state` is a directory; second sandbox: `repo/.ui-state` is a symlink to `sb/elsewhere.txt` with content `keep`; third (non-root only): `repo` is mode 0555 so creating `.ui-state` fails; `setup ui --host nixlab`, Enter, Enter, any key, q | same keys in all | UI exit 0, the success result line shows, the link effect is present; first: the directory is still there; second: `sb/elsewhere.txt` still reads `keep`; third: `.ui-state` absent and no `Permission denied` in the terminal output |
| T-0227 | REQ-UI-015, REQ-017 | pty; state `host=none`, `tools=claude`, `groups=web`; `setup ui --host nixlab` | keys Right, Enter, Enter, any key, q (mode `render`) | exit 0; `repo/.ui-state` is `host=nixlab`, `tools=claude`, `groups=web` — host replaced, the two unused fields kept byte for byte |
| T-0228 | REQ-UI-019 | state `host=nixlab`, `tools=opencode`, `groups=all`; add group `extra` to the sandbox copy of `setup.sh` plus `repo/skills/extra/demo/SKILL.md`; second sandbox pty with only `home/.claude` detected, key burst to checking every group box on the default `core` selection | `setup ui --print-plan` before and after adding the group; execute the `setup` line after; pty `setup ui --host nixlab`, Enter, Enter, any key, q | no line carries `--group` in either dump; the run links `demo` into the opencode skills; the state is unchanged by the plan and direct run; the pty run writes `host=nixlab`, `tools=claude`, `groups=all` |
| T-0229 | REQ-UI-017 | pty with `FAKE_OLLAMA_LOG` set; default fakes, no state; `setup ui --host nixlab` in mode `pull`; second sandbox the same in mode `full` | keys to the mode, Enter, Enter, any key, q | both exit 0 with the fake ollama called; `pull` writes `host=nixlab` alone; `full` writes `host=nixlab`, `tools=opencode`, `groups=core` |
| T-0230 | REQ-UI-020 | pty; `setup ui --host nixlab --group web`; only `home/.claude` detected; keys: `j` then `r`, then `r` then Enter, then any key and `q` | pty keys | exit 0; after the first step the review screen shows the command naming `nixlab` and `claude`; the second `r` on review is ignored and the Enter runs; the result line shows; `repo/.ui-state` records `host=nixlab`, `tools=claude`, `groups=web` |
