# CLI contract — the three scripts under test

The external boundary this suite asserts. Every row is derived from the source
cited beside it; a change to the source that changes a row must change this
file and the mapped test together (`testing/trace.md`).

## IF-0001 — `setup.sh`

Entry: `bash setup.sh [options] <command> [args]` (`setup.sh:114-212`).

### Grammar

| Input | Result |
| --- | --- |
| no command | runs `all` (`setup.sh:1158`) |
| `pull`, `render`, `link`, `list-groups`, `sync`, `all`, `help` | selects the command |
| first non-flag, non-command word after `link`/`all` | tool list, comma-separated (`setup.sh:1143-1151`) |
| `--host N`, `--host=N` | host profile; second occurrence is an error |
| `--host` with no value, `--group` with no value | error, exit 1 (`setup.sh:1101`, `:1122`) |
| `--group N`, `--group=N` | group list; second occurrence is an error |
| `--dry-run` | read-only preview for `pull`, `render`, `link`, `all`; for `sync` see IF-0003 |
| `--check` on any command other than `render` | error, exit 1 (`setup.sh:1163`) |
| `--check` together with `--dry-run` on `render` | `--check` wins: reports drift and exits 1, writes nothing (`setup.sh:386-388`) |
| `-h`, `--help`, `help` | prints usage, exit 0 |
| any unknown word | error, exit 1 (`setup.sh:1140`, `:1150`) |
| anything after `sync` | passed to `sync-agents.py`, with two rewrites (`setup.sh:1043-1060`) |

`sync` argument rewrites (`setup.sh:1043-1060`):

| Form | Rewritten to |
| --- | --- |
| `setup sync` (no arguments) | `check --all` |
| `setup sync --dry-run apply …` | `apply … --dry-run` |
| `setup --dry-run sync apply …` (no `--dry-run` already) | `apply --dry-run …` |

### Host and group selection

| Rule | Source |
| --- | --- |
| host = `--host`, else `HOST_PROFILE`, else none; `--host none` means deliberate no-host | `setup.sh:942-966` |
| a host name must resolve to `hosts/<name>.jsonc`; missing → exit 1, message names the path | `setup.sh:956-961` |
| host selection applies to `render`, `link`, `pull`, `all` only; `list-groups`, `sync`, `help` ignore it | `setup.sh:1169-1171` |
| group = `--group`, else `SKILL_GROUP`, else `all` | `setup.sh:923-940` |
| `all` combined with another group, an empty name, or an unknown name → exit 1 | `setup.sh:875-906` |

### Commands and effects

| Command | Exit 0 | Exit 1 | Exit 2 | File-system effect | Source |
| --- | --- | --- | --- | --- | --- |
| `pull` | models pulled (or `--dry-run` listed); no host → "nothing to pull" | `ollama` not on `PATH`; host profile unreadable ("Cannot read the pull entries"); `scripts/render-configs.py` missing or `python3` missing | — | none (calls `ollama pull` per model) | `setup.sh:338-375`, `:285-294` |
| `pull`, `ollama pull` fails | — | — | — | **exit status is `ollama`'s own** (`set -e`, `setup.sh:2`); later models and later commands do not run | `setup.sh:370` |
| `render` | targets installed, unchanged, or reported (`--dry-run`) | `--check` found drift | compose, validate, verify, downgrade-guard, or IO failure | installs `~/.config/opencode/opencode.jsonc`, `~/.claude/settings.json`, `~/.codex/config.toml`; foreign target renamed `.bak[.N]`; `--dry-run` and `--check` write nothing; renders one tool per process in order opencode → claude → codex, so a failure leaves earlier tools installed and later tools untouched, and a failing tool writes no target of its own | `setup.sh:380-400`, `render-configs.py:1033-1066` |
| `render` with renderer missing | — | "Render helper not found" | — | none | `setup.sh:285-294` |
| `link [tools]` | entries linked and each tool's config rendered | unknown tool; failed non-fatal entry | renderer error → stops that tool before its remaining entries; a missing `file` source or missing `entries`/`tree` source → "Source not found", entries already linked for that tool stay | per-entry symlinks in a real destination dir; foreign entry → `.bak`; our stale links removed; see IF-0001a | `setup.sh:990-1018`, `:476-611`, `:614-721` |
| `list-groups` | prints one line per group then `all`: `name  count  members` | — | — | none | `setup.sh:976-988` |
| `sync …` | see IF-0003 | drift or audit failure; setup-level usage error | helper usage/format error | mirror files on `apply` only | `setup.sh:1031-1061` |
| `sync` with helper missing | — | "Sync helper not found" | — | none | `setup.sh:1033-1036` |
| `all` | `pull` then `link` for the default tool (`opencode`) | first failure | renderer error | as `pull` + `link` | `setup.sh:1020-1025` |
| `help` | prints usage | — | — | none | `setup.sh:114-212` |

### IF-0001a — link effects

| Rule | Source |
| --- | --- |
| the tool's render runs before its other entries | `setup.sh:222-247` |
| destination becomes a real directory; each entry is one symlink to the repo | `setup.sh:476-530` |
| a symlink already pointing at the same source is left alone | `setup.sh:529-532`, `:661-666` |
| a symlink elsewhere is replaced, no backup | `setup.sh:664-669` |
| a foreign file/dir at a `file`/`dir` destination is moved to `<path>.bak` | `setup.sh:671-677` |
| a foreign entry inside a linked directory is moved to `<entry>.bak` | `setup.sh:549-555` |
| a foreign file at an `entries`/`tree` destination path is moved to `<dst>.bak` and replaced by a real directory | `setup.sh:502-509` |
| a whole-directory symlink at an `entries`/`tree` destination is replaced by a real dir with per-entry links | `setup.sh:489-496` |
| a missing `dir` source is created inside the repo, then linked | `setup.sh:645-650` |
| a missing `file` source or `entries`/`tree` source → exit 2 | `setup.sh:627-637`, `:651-654` |
| shared skills link flat from `skills/<group>/<skill>`; a tool's own `skills/` entries link too | `setup.sh:451-474`, `:79-110` |
| under `--group`, every linked entry is filtered by its group name; an entry in no group (the opencode plugin `agent-identity`) is **not linked**, and a previously linked one is removed | `setup.sh:524-527`, `:583-586` |
| codex checks name collisions and group coverage before linking | `setup.sh:703-707` |
| links into the repo that are no longer selected, or whose target was deleted upstream, are removed; foreign links and real files untouched | `setup.sh:574-611` |

## IF-0002 — `scripts/render-configs.py`

Entry: `render-configs.py [--host NAME] [--repo DIR] [mode] [TOOL...]`
(`scripts/render-configs.py:1004-1066`).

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

| Rule | Source |
| --- | --- |
| all tools named in one invocation are composed and validated before the first write | `render-configs.py:668-675`, `:959-992` |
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
