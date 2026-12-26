# Data model

All state is transient: one sandbox per case, under the system temporary
directory (`tempfile.mkdtemp(prefix="cw-test-")`, respecting `TMPDIR`).
Nothing persists between cases.

## Sandbox layout

| Path | Kind | Content |
| --- | --- | --- |
| `<sb>/.sandbox` | file | ownership marker written by `create()`; `close()` refuses to remove a root without it |
| `<sb>/repo/` | directory | working-tree copy: all files except root-level `.git`, `.claude`, `.codex`, `.omx`, `.ui-state`, `docs`, `tests`, and any `__pycache__` directory at any depth. Exclusions are anchored: `codex/skills/docs` is kept |
| `<sb>/home/` | directory | `HOME` for every command; targets land at `home/.config/opencode/`, `home/.claude/`, `home/.codex/`, `home/.agents/skills/` |
| `<sb>/bin/` | directory | the requested fakes only: `ollama` (0755), `opencode` (0755) |
| `<sb>/tools/` | directory | symlinks to the resolved host paths of the fixed tool set A-5 |
| `<sb>/tmp/` | directory | `TMPDIR` for the commands, so `tempfile.mkstemp` and `verify` scratch trees stay inside the sandbox |
| `<sb>/custom_llm/` | directory, optional | default custom-overlay fixture location (`<repo>/../custom_llm`); created only by a case, never by `create()` |
| `<sb>/ollama.log` | file, optional | one `pull <model>` argv line per fake `ollama` invocation |
| `<sb>/opencode.log` | file, optional | one argv line per fake `opencode` invocation |
| `<sb>/env.json` | file | the environment a case can patch before running commands |

The copy excludes `.git` so no case can touch repository history, excludes the
per-machine tool directories (`.claude`, `.codex`, `.omx`) because they are not
part of the product, excludes the UI's remembered selection (`.ui-state`) so a
developer's last pick never seeds a case, and excludes root `docs/` and `tests/`
to keep the copy small. It includes uncommitted edits and untracked files under
the copied directories.

## Closed environment

| Variable | Value |
| --- | --- |
| `HOME` | `<sb>/home` |
| `PATH` | `<sb>/bin:<sb>/tools` — nothing else. The opt-in real-verify sandbox (T-0150) appends one host directory through `sanction_host_fake()` |
| `TMPDIR` | `<sb>/tmp` |
| `PYTHONDONTWRITEBYTECODE` | `1` — `sync-agents.py:363-373` imports `render-configs.py` through `importlib`, which otherwise writes `scripts/__pycache__/` and breaks a no-write proof |
| `TERM` | `dumb` (plain tags, `setup.sh:14-29`) |
| `NO_COLOR` | `1` |
| `LC_ALL` | `C.UTF-8` (fallback `C`) |
| `HOST_PROFILE`, `SKILL_GROUP` | removed unless the case sets them |
| `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_CACHE_HOME`, `XDG_STATE_HOME` | removed |
| `OPENCODE_CONFIG_DIR` and other `OPENCODE_*` | removed |
| `FAKE_*` | removed unless the case sets them |

The child environment is built from scratch (not inherited), then patched from
`env.json` for the case. Nothing from the invoking shell leaks in except the
values above and `HOME`-independent system paths resolved into `tools/`.

## Records

### RunResult

| Field | Type | Meaning |
| --- | --- | --- |
| `argv` | `list[str]` | the full command line, e.g. `["bash", "setup.sh", "link"]` |
| `cwd` | `Path` | always `<sb>/repo` |
| `returncode` | `int` | process exit code |
| `stdout`, `stderr` | `str` | captured, text, UTF-8 |

### Snapshot entry

`snapshot()` returns `dict[str, Entry]` keyed by path relative to `<sb>`, for
the entries under `home/`, `repo/`, `bin/`, and `custom_llm/` (not those
directories themselves), excluding `tmp/`, the fake logs, and `env.json`.

| Field | Type | Meaning |
| --- | --- | --- |
| `kind` | `file` / `dir` / `link` | from `lstat` |
| `mode` | `int` | permission bits only (`st_mode & 0o7777`) |
| `size` | `int` | bytes, `0` for dirs and links |
| `mtime_ns` | `int` | modification time |
| `digest` | `str` | SHA-256 of content, files only; empty otherwise |
| `link` | `str` | link text, links only; empty otherwise |

`assert_unchanged(before)` compares kind, mode, size, digest, link and mtime for
every entry, plus added and removed paths. Directory mtimes therefore count: a
run that creates and removes a temporary file inside the sandbox is a failure.

## Identity and naming

- Test case IDs: `T-NNNN`, grouped in blocks of 10 by area (see
  `testing/cases.md`).
- Fixtures are created inside a case from the copied tree; there are no shared
  fixture files on disk except the two fakes.
- A host profile created by a case lives at `<sb>/repo/hosts/<name>.jsonc`.
