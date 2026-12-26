# CLI contract — the three scripts under test

The external boundary this suite asserts. Every row is derived from the source
cited beside it; a change to the source that changes a row must change this
file and the mapped test together (`testing/trace.md`).

## IF-0001 — `setup.sh`

Entry: `bash setup.sh [options] <command> [args]` (`setup.sh:126-249`).

### Grammar

| Input | Result |
| --- | --- |
| no command | with no arguments at all and both stdin and stdout a terminal, runs `ui`; otherwise runs `all` (`setup.sh:1416-1426`) |
| `pull`, `render`, `link`, `list-groups`, `sync`, `all`, `ui`, `help` | selects the command |
| first non-flag, non-command word after `link`/`all` | tool list, comma-separated (`setup.sh:1401-1409`) |
| `--host N`, `--host=N` | host profile; second occurrence is an error |
| `--host` with no value, `--group` with no value | error, exit 1 (`setup.sh:1359`, `:1168`) |
| `--group N`, `--group=N` | group list; second occurrence is an error |
| `--dry-run` | read-only preview for `pull`, `render`, `link`, `all`; for `sync` see IF-0003 |
| `--check` on any command other than `render` | error, exit 1 (`setup.sh:1430-1432`) |
| `--print-plan` | only with `ui`; prints the composed plan; needs no TTY; on any other command, error, exit 1 (`setup.sh:1436-1439`) |
| `--check` together with `--dry-run` on `render` | `--check` wins: reports drift and exits 1, writes nothing (`setup.sh:423-425`) |
| `-h`, `--help`, `help` | prints usage, exit 0 |
| any unknown word | error, exit 1 (`setup.sh:1398`, `:1196`) |
| anything after `sync` | passed to `sync-agents.py`, with two rewrites (`setup.sh:1272-1289`) |

`sync` argument rewrites (`setup.sh:1272-1289`):

| Form | Rewritten to |
| --- | --- |
| `setup sync` (no arguments) | `check --all` |
| `setup sync --dry-run apply …` | `apply … --dry-run` |
| `setup --dry-run sync apply …` (no `--dry-run` already) | `apply --dry-run …` |

### Host and group selection

| Rule | Source |
| --- | --- |
| host = `--host`, else `HOST_PROFILE`, else none; `--host none` means deliberate no-host | `setup.sh:1170-1194` |
| a host name must resolve to `hosts/<name>.jsonc`; missing → exit 1, message names the path | `setup.sh:1184-1189` |
| host selection applies to `render`, `link`, `pull`, `all` only; `list-groups`, `sync`, `help` ignore it; `ui` receives the raw spec as a seed and validates it itself (MOD-0004) | `setup.sh:1443-1446` |
| group = `--group`, else `SKILL_GROUP`, else `all`; `ui` receives `--group`/`SKILL_GROUP` as a seed and validates it itself (MOD-0004) | `setup.sh:1145-1162`, `:1231-1233` |
| `ui` seed order: flag, then `HOST_PROFILE`/`SKILL_GROUP`, then `<repo>/.ui-state`, then the default; only the flag and environment specs exit 1 when bad | MOD-0004 |
| `all` combined with another group, an empty name, or an unknown name → exit 1 | `setup.sh:1103-1134` |

### Commands and effects

| Command | Exit 0 | Exit 1 | Exit 2 | File-system effect | Source |
| --- | --- | --- | --- | --- | --- |
| `pull` | models pulled (or `--dry-run` listed); no host → "nothing to pull" | `ollama` not on `PATH`; host profile unreadable ("Cannot read the pull entries"); `scripts/render-configs.py` missing or `python3` missing | — | none (calls `ollama pull` per model) | `setup.sh:375-412`, `:285-294` |
| `pull`, `ollama pull` fails | — | — | — | **exit status is `ollama`'s own** (`set -e`, `setup.sh:2`); later models and later commands do not run | `setup.sh:407` |
| `render` | targets installed, unchanged, or reported (`--dry-run`) | `--check` found drift | compose, validate, verify, downgrade-guard, or IO failure | installs `~/.config/opencode/opencode.jsonc`, `~/.claude/settings.json`, `~/.codex/config.toml`; foreign target renamed `.bak[.N]`; `--dry-run` and `--check` write nothing; renders one tool per process in order opencode → claude → codex, so a failure leaves earlier tools installed and later tools untouched, and a failing tool writes no target of its own | `setup.sh:417-437`, `render-configs.py:1136-1176` |
| `render` with renderer missing | — | "Render helper not found" | — | none | `setup.sh:321-330` |
| `link [tools]` | entries linked and each tool's config rendered | unknown tool; failed non-fatal entry | renderer error → stops that tool before its remaining entries; a missing `file` source or missing `entries`/`tree` source → "Source not found", entries already linked for that tool stay | per-entry symlinks in a real destination dir; foreign entry → `.bak`; our stale links removed; see IF-0001a | `setup.sh:1218-1247`, `:476-611`, `:614-721` |
| `list-groups` | prints one line per group then `all`: `name  count  members` | — | — | none | `setup.sh:1204-1216` |
| `sync …` | see IF-0003 | drift or audit failure; setup-level usage error | helper usage/format error | mirror files on `apply` only | `setup.sh:1260-1290` |
| `sync` with helper missing | — | "Sync helper not found" | — | none | `setup.sh:1262-1265` |
| `ui` | quit from a menu; `--print-plan` printed the plan | bad seed (`--host`/`--group` spec), not a TTY, or `TERM=dumb` | discovery failure (`list-groups` failed), invalid argv word | `<repo>/.ui-state` written after an exit-0, non-dry `setup`/`render`/`pull`/`full` run that the UI launched (IF-0006); a run inside the UI otherwise has the effect of the command it composes, run in the foreground; a run's result never changes the UI exit code | MOD-0004, `docs/ui/screens.md` |
| `ui --print-plan` | prints one `bash <repo>/setup.sh …` line per selectable mode, in mode order, then exits | bad `--host`/`--group` seed | discovery failure | none; reads `<repo>/.ui-state` as a seed | MOD-0004, `docs/ui/screens.md` |
| `ui` with `--host`, `--group`, `--dry-run` | forwarded raw to the UI as seeds for the initial selection; `setup.sh` does not resolve them for `ui` | — | — | none | MOD-0004 |
| `all` | `pull` then `link` for the default tool (`opencode`) | first failure | renderer error | as `pull` + `link` | `setup.sh:1249-1254` |
| `help` | prints usage | — | — | none | `setup.sh:126-248` |

### IF-0001a — link effects

| Rule | Source |
| --- | --- |
| the tool's render runs before its other entries | `setup.sh:258-283` |
| destination becomes a real directory; each entry is one symlink to the repo | `setup.sh:513-568` |
| a symlink already pointing at the same source is left alone | `setup.sh:567-570`, `:661-666` |
| a symlink elsewhere is replaced, no backup | `setup.sh:716-721` |
| a foreign file/dir at a `file`/`dir` destination is moved to `<path>.bak` | `setup.sh:723-729` |
| a foreign entry inside a linked directory is moved to `<entry>.bak` | `setup.sh:594-600` |
| a foreign file at an `entries`/`tree` destination path is moved to `<dst>.bak` and replaced by a real directory | `setup.sh:540-547` |
| a whole-directory symlink at an `entries`/`tree` destination is replaced by a real dir with per-entry links | `setup.sh:527-534` |
| a missing `dir` source is created inside the repo, then linked | `setup.sh:697-702` |
| a missing `file` source or `entries`/`tree` source → exit 2 | `setup.sh:679-689`, `:651-654` |
| shared skills link flat from `skills/<group>/<skill>`; a tool's own `skills/` entries link too | `setup.sh:488-511`, `:79-110` |
| under `--group`, every linked entry is filtered by its group name; an entry in no group (the opencode plugin `agent-identity`) is **not linked**, and a previously linked one is removed | `setup.sh:562-565`, `:583-586` |
| codex checks name collisions and group coverage before linking | `setup.sh:755-759` |
| links into the repo that are no longer selected, or whose target was deleted upstream, are removed; foreign links and real files untouched | `setup.sh:619-663` |
| after a tool's repo entries, the custom overlay links are handled per IF-0005: `LOCAL.md` (opencode, claude), skill links (all three); not filtered by `--group` | IF-0005 |

## IF-0002 — `scripts/render-configs.py`

Entry: `render-configs.py [--host NAME] [--repo DIR] [mode] [TOOL...]`
(`scripts/render-configs.py:1103-1176`).

| Mode | Writes | Exit |
| --- | --- | --- |
| default | installs, skipping unchanged targets; foreign target is overwritten without a backup unless `--backup-if-foreign` | 0; 2 on any `ConfigError` |
| `--check` | nothing | 0 clean, 1 drifted, 2 error |
| `--dry-run` | nothing | 0 (even when drifted) |
| `--verify` alone | nothing | 0; 2 on `ConfigError` |
| `--verify --backup-if-foreign` | verifies first, then installs | 0; 2 if verify fails |
| `--verify` with a tool list that is not opencode | nothing | 2 (`cmd_verify` needs the opencode target) |
| `--pull` | nothing; prints `pull` entries one per line | 0; 2 |
| `--print-target TOOL` | nothing; prints the expanded target path | 0; 2 |
| `--print-marker TOOL` | nothing; prints the generated marker | 0; 2 |
| `--repo DIR` | resolves the repo root from `DIR` instead of the script's parent | — |
| `--custom-dir DIR` | uses `DIR` as the overlay folder for the Codex append (IF-0005); overrides `CUSTOM_LLM_DIR`; `setup.sh` always passes its resolved folder | — |

| Rule | Source |
| --- | --- |
| all tools named in one invocation are composed and validated before the first write | `render-configs.py:738-746`, `:959-992` |
| target modes: opencode 0600, claude 0600, codex 0644 | `:108` |
| generation marker: first-line comment for opencode/codex, `_generated` key for claude | `:331-346` |
| a generated target gets no backup; a foreign regular target is renamed to the first free `.bak` / `.bak.1` / `.bak.2`… | `:875-907` |
| a symlink target is replaced by a regular file via `os.replace`; its referent is not written | `:208-221`, `:885-890` |
| hostless render over a host-generated target → exit 2, no write; `--host none` allowed | `:366-376`, `:1058` |
| `${NAME}` expanded from the environment; unset or empty → exit 2 naming profile, key path, variable | `:469-507` |
| unknown host-profile key or wrong type → exit 2 | `:395-466` |
| opencode verify: exit non-zero, config path absent from stdout (`:786-787`), or `kind=invalid` diagnostic naming the path → exit 2; `kind=unsupported` passes | `:778-798`, `:848-873` |
| `opencode` absent from `PATH` → warning on stderr, install continues | `:849-853` |
| diff output masks credential values; installed files keep them | `:714-738` |
| Codex `developer_instructions`: general value, one blank line, then `<overlay>/AGENTS.md` trimmed, when that file exists and is non-empty; no expansion of `${NAME}`; part of `--check` and `--dry-run` | IF-0005 |

## IF-0003 — `scripts/sync-agents.py`

Entry: `sync-agents.py <check|apply|audit|list> [--tool claude|codex|both] …`
(`scripts/sync-agents.py:710-754`). A missing or unknown subcommand — including
a bare `sync-agents.py` — is an argparse usage error, exit 2.

| Action | Exit 0 | Exit 1 | Exit 2 | Writes | Source |
| --- | --- | --- | --- | --- | --- |
| `check [--all] [agent…]` | no drift, no audit failure | any drift or hard audit finding | unknown agent, bad tool name, unreadable source, unloadable host profile | nothing | `:593-625` |
| `apply …` (no `--dry-run`) | applied and post-apply audit clean | post-apply audit failed | no agent named, unknown agent, bad tool | named mirrors; `check`-style audit report on every named agent | `:627-669` |
| `apply … --dry-run` | diff printed; **no audit runs** | — | as above | nothing | `:652-660` |
| `audit` | clean | any hard finding | no agents, no host profiles, profile error | nothing | `:671-681` |
| `list` | always | — | — | nothing | `:683-700` |

| Rule | Source |
| --- | --- |
| `--tool` must follow the action word | `:717-735` |
| hard findings: foreign frontmatter key (`MIRROR_KEYS`), a `model` key, a host-profile model ID as a whole token | `:81-104`, `:438-469` |
| advisory findings (missing optional key, another tool's mechanism named) do not change the exit code; `audit` prints status `warn` (`:491`), `check` prints `review` (`:607`) | `:438-469`, `:488-494` |
| an agent with no mirror file is reported `missing` by `list` and `no mirror` by `check`; the opencode-only primaries `build`, `design`, `plan` have no mirror | `:602-612`, `:693-699` |
| the audit reads its model IDs through the renderer's host loader | `:416-435` |
| frontmatter keys other than `description` are preserved by `apply` | `:510-540` |

## IF-0005 — custom overlay (`CUSTOM_LLM_DIR`, default `<repo>/../custom_llm`)

Standalone folder read by `setup.sh link` and `render-configs.py`. It can be
absent; nothing is ever written into it. Design:
`docs/requirements/features/custom-llm.md`.

### Resolution

| Rule | Applies to |
| --- | --- |
| `--custom-dir DIR` wins when given | `render-configs.py` only |
| else `CUSTOM_LLM_DIR` when set and non-empty | both |
| else `<repo>/../custom_llm` (`<repo>` = directory holding `setup.sh`, or `--repo` for the renderer) | both |
| the result is normalised to an absolute path with `..` collapsed before it is read or linked; a relative value is taken against the command's working directory | both |
| `setup.sh` resolves the folder once and passes it to every renderer call as `--custom-dir`, so both processes use the same folder | `setup.sh` |
| absent directory: `setup.sh link` creates it with a `skills/` subdirectory, writes nothing else, creates no overlay links, removes stale ones, and leaves the Codex text unchanged; `render` and `--dry-run` create nothing; a plain file at that path exits 1 | `setup.sh` |

### Overlay layout

| Path | Kind | Meaning |
| --- | --- | --- |
| `<overlay>/AGENTS.md` | optional file | markdown added to the system prompt; `${NAME}` is literal, not expanded |
| `<overlay>/skills/<name>/` | optional dirs | one skill per directory, flat-linked like a shared skill |

### Installed by `setup.sh link` (per tool, after its repo entries)

| Tool | Prompt link | Skill link destination |
| --- | --- | --- |
| opencode | `~/.config/opencode/LOCAL.md` → `<overlay>/AGENTS.md` | `~/.config/opencode/skills/<name>` |
| claude | `~/.claude/LOCAL.md` → `<overlay>/AGENTS.md` | `~/.claude/skills/<name>` |
| codex | none (text rendered into config, below) | `~/.agents/skills/<name>` |

| Rule | Source |
| --- | --- |
| prompt link only when `AGENTS.md` exists; when it is absent, a symlink at that path pointing under `<overlay>` is removed and a real file or foreign symlink there is left untouched | IF-0005 |
| skill link is made for every directory entry under `<overlay>/skills/`, not filtered by `--group` or `SKILL_GROUP` | IF-0005 |
| collision with a shared repo skill (`skills/*/<name>`), or with a named selected tool's own skill (`codex/skills/<name>`), is scanned for every overlay name before anything is linked and exits 1 with `Custom skill name collision: <name>`; that run writes nothing | IF-0005 |
| where a link is created, destination rules follow IF-0001a: already-correct link skipped; foreign symlink replaced, no backup; real file/dir renamed `<path>.bak` | IF-0001a |
| a symlink whose target lies under `<overlay>` is "ours" for in-place replacement by the repo-entry pass, is removed only when its source is gone (or the overlay is absent), and is never group-filtered; a name shared with a repo skill is caught by the collision scan, which runs first and writes nothing | IF-0001a, IF-0005 |
| the custom phase runs after a tool's repo entries and does not use the `file` entry path (a missing overlay source is never exit 2) | IF-0005 |
| `--dry-run` prints `Would link` / `Would remove` lines for these actions and writes nothing | IF-0001 |

### Fixed include hooks in the general sources

| Source | Line |
| --- | --- |
| `opencode/opencode.jsonc` | top-level `"instructions": ["~/.config/opencode/LOCAL.md"]` |
| `claude/CLAUDE.md` | final line `@~/.claude/LOCAL.md` |
| Codex (renderer) | `developer_instructions` = general value + `"\n\n"` + trimmed `<overlay>/AGENTS.md` when the file exists and is non-empty; else the general value unchanged. Rewritten as one assignment through the TOML string encoder, so quotes, backslashes, and newlines stay valid TOML |

The two tool-side hooks are unconditional: both tools skip a missing include
file (opencode docs, Claude Code memory docs; see ADR-0007). Changing
`AGENTS.md` after a render makes `render --check` exit 1 for Codex and
`--dry-run` print the diff.

## IF-0006 — remembered UI selection (`<repo>/.ui-state`)

A hidden file at the repository root, listed in `.gitignore`, written only by
`scripts/setup-ui.sh` (MOD-0004). Full design in
`architecture/modules/setup-ui.md`.

### Format

| Rule | Value |
| --- | --- |
| lines | `key=value`, one per key, newline-terminated; read with bash builtins, never `sourced` |
| keys | `host`, `tools`, `groups`; any other key is ignored |
| `host` | a host profile name under `hosts/`, or `none` |
| `tools` | checked tool names in `UI_TOOLS` order, joined with `,` |
| `groups` | `all` when every group box was checked, else checked names in `list-groups` order, joined with `,` |

### Read

| Rule |
| --- |
| a missing, unreadable, or symlinked file is empty state; no message, no error |
| a line with no `=`, an empty value, or an unknown key is ignored |
| a field that fails validation (unknown host, unknown or empty group or tool name, `all` combined with a name) is ignored and its default applies; other fields are unaffected |
| a bad state field never exits non-zero; a bad `--host`/`--group` flag or environment seed still exits 1 (IF-0001) |
| `--print-plan` and the picker seed from the same chain: flag > env > state > default |

### Write

| Rule |
| --- |
| written after a run inside the UI whose child exits 0, mode `setup`, `render`, `pull`, or `full`, with `--dry-run` off |
| `setup` and `full` write `host`, `tools`, `groups`; `render` and `pull` write `host` only; `check`, a dry run, a failed child, and a quit write nothing |
| a field the run did not use keeps its previous value; the file is re-read at write time and only used keys are replaced |
| a write failure, a read-only repo, a symlink, a directory, or a non-regular file (e.g. a FIFO) at the path is ignored with no output: the result line and exit code are unchanged |
| last writer wins |
