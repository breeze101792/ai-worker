# Feature — host-local overlay (`../custom_llm`)

Status: implemented. Requirements: REQ-OVL-001…REQ-OVL-008 in
[../requirements.md](../requirements.md). Contract: IF-0005 in
[../../contracts/cli.md](../../contracts/cli.md). Decision:
[ADR-0007](../../architecture/decisions/ADR-0007-custom-overlay.md).

## Goal

Let one machine carry its own system-prompt text and its own skills in a
standalone folder that is not part of this repository. Every
`setup.sh link --host <host>` reads the folder, installs the prompt into all
three tools' system prompt, and links the skills beside the shared ones.

The folder has no dependency on this repository: it can be its own git repo,
moved, copied between machines, or absent. The repository still works when the
folder does not exist.

## Folder layout

The overlay directory is resolved in this order:

1. `--custom-dir DIR` — `render-configs.py` only (IF-0005)
2. `$CUSTOM_LLM_DIR` — when set and non-empty
3. `<repo>/../custom_llm` — the default (`setup.sh` lives in `<repo>`)

The chosen path is normalised to an absolute path with `..` collapsed before
it is read or linked, so link targets never contain `..` and a relative value
is taken against the command's working directory. `setup.sh` resolves the
overlay once and passes it to `render-configs.py` as `--custom-dir`; the two
processes therefore always agree on the folder, even through a symlinked repo
checkout.

```
custom_llm/
├── AGENTS.md                 optional: extra system-prompt text
└── skills/
    └── <name>/
        └── SKILL.md          one directory per skill, same shape as skills/<group>/<skill>
```

- `AGENTS.md` is plain markdown. It is appended after the tool's own rules.
  `${NAME}` inside it is **not** expanded (only host profiles expand).
- `skills/<name>` is linked flat, exactly like a shared skill directory.
- Neither path is required. An empty folder, or no folder, is a no-op.
- The first `setup link` creates the folder and its `skills/` subdirectory when
  they are absent, and writes nothing else: it never creates `AGENTS.md` and
  never edits the contents. `render` and `--dry-run` create nothing. A plain
  file at the overlay path makes `link` exit 1 naming the path.

## What gets installed

| Tool | Prompt | Skills |
| --- | --- | --- |
| opencode | `~/.config/opencode/LOCAL.md` symlink, read through `instructions` in the general config | `~/.config/opencode/skills/<name>` |
| Claude Code | `~/.claude/LOCAL.md` symlink, read through `@~/.claude/LOCAL.md` in `claude/CLAUDE.md` | `~/.claude/skills/<name>` |
| Codex | no file include exists in Codex: `render-configs.py` appends the text of `<overlay>/AGENTS.md` to `developer_instructions` in the rendered `~/.codex/config.toml` | `~/.agents/skills/<name>` |

The two fixed include hooks live in the general sources, so they are present on
every machine whether or not an overlay exists, and a missing file is skipped by
both tools:

- `opencode/opencode.jsonc`: top-level `"instructions": ["~/.config/opencode/LOCAL.md"]`
- `claude/CLAUDE.md`: a final line `@~/.claude/LOCAL.md`

Both tools read the include file and skip it when it cannot be read (missing
path, or a symlink whose target is gone — both fail the read with ENOENT).
That assumption is A-6 in [../scope.md](../scope.md).

Codex has no file include. Its overlay text is baked into the rendered config,
so after editing `AGENTS.md` run `setup.sh render --host <host>` (or
`setup.sh link <tool> --host <host>`) for Codex to pick it up. opencode and
Claude read the symlink at startup. A bare `setup.sh link` links opencode only;
name `claude` and `codex` to get their links too.

## Flows

### F-OVL-1 — Add or edit the overlay

1. Create `../custom_llm/AGENTS.md` and/or `../custom_llm/skills/<name>/SKILL.md`.
   If the folder is absent, the first `link` creates it with `skills/`.
2. `bash setup.sh link opencode,claude,codex --host <host> --dry-run` — preview.
3. `bash setup.sh link opencode,claude,codex --host <host>`.
4. Restart the tools. For Codex, the render in step 3 already re-baked the text.

### F-OVL-2 — Remove the overlay

Delete the folder or the file, then run `setup.sh link <tools> --host <host>`
again. Links into the overlay folder are removed. Until that run, a `LOCAL.md`
symlink whose target is gone is unreadable, and both tools skip an unreadable
include the same way as a missing one (A-6). Re-render
(`setup.sh render --host <host>`) to drop the Codex text from
`~/.codex/config.toml`.

### F-OVL-3 — Use another folder

Set `CUSTOM_LLM_DIR=/path/to/folder` for both `setup.sh` and `render-configs.py`,
or pass `--custom-dir /path/to/folder` to `render-configs.py`.

## Edge cases

| Case | Behaviour |
| --- | --- |
| Overlay folder absent | `link` creates the empty folder with `skills/` and makes no custom links; `render` leaves `developer_instructions` equal to the general value |
| Plain file at the overlay path | `setup link` exits 1, stderr `Custom overlay is not a directory: <path>`; the file is untouched |
| `AGENTS.md` absent, `skills/` present | skills link; no `LOCAL.md`; codex config unchanged |
| Custom skill name equals a repo shared skill, or for a selected tool one of its own skills | `setup.sh link` exits 1, stderr `Custom skill name collision: <name>`; no custom skill link is written for any tool in that run (all names are scanned before the first custom link) |
| `--group core` | custom skills still link; the group filter applies to repo entries only |
| Custom skill directory removed | its three links are removed on the next `link` |
| `AGENTS.md` absent and a real file or foreign symlink sits at `LOCAL.md` | left untouched; only a symlink pointing into the overlay is removed |
| Foreign file/dir at a custom skill destination, or at `LOCAL.md` when `AGENTS.md` is being linked | moved to `<path>.bak`, link created (same rule as IF-0001a) |
| Foreign symlink at a custom destination being linked | replaced by the link to the overlay, no backup |
| Overlay symlink already at a repo skill name | the collision check runs first, so the run exits 1 and writes nothing; the existing overlay link stays |
| `AGENTS.md` has `"`, `\`, or several lines | renders valid TOML: the combined text is encoded as one TOML string value |
| Second identical `link` | nothing changes, exit 0 |
| `--dry-run` | prints `Would …` lines, writes nothing |
| `${VAR}` inside `AGENTS.md` | left literal |
| `hosts/<host>.jsonc` downgrade guard | unchanged: only the three config targets participate |

## Acceptance criteria

| ID | Criterion |
| --- | --- |
| REQ-OVL-001 | Overlay directory resolves as rule 1→2→3, normalised to an absolute path; an absent directory is created empty by `link` (not by `render` or `--dry-run`), a plain file at that path exits 1, and `setup.sh` passes its resolved folder to the renderer as `--custom-dir` |
| REQ-OVL-002 | With `AGENTS.md` present, the two `LOCAL.md` symlinks exist and the Codex rendered `developer_instructions` ends with the overlay text after one blank line; with it absent, no link is created and Codex text carries it not at all |
| REQ-OVL-003 | Every `<overlay>/skills/<name>` directory is a flat symlink in all three skill directories, independent of `--group` |
| REQ-OVL-004 | A name colliding with a repo skill exits 1 naming the name, before any custom link is written for any tool in that run |
| REQ-OVL-005 | Stale links into the overlay are removed; when the overlay creates no link, a real file or foreign symlink at the destination is untouched; when it creates one, IF-0001a rules apply |
| REQ-OVL-006 | `--dry-run` writes nothing; a second `link` leaves the tree byte-identical |
| REQ-OVL-007 | Codex overlay text is part of `--check` drift and `--dry-run` diff, is TOML-encoded for any content (quotes, backslashes, newlines), and editing `AGENTS.md` makes `render --check` exit 1 |
| REQ-OVL-008 | `setup all` links the overlay as `link` does, and an overlay present changes no config target; no overlay file is ever written |

## Build checklist

Source files to change (`build`), no other product file:

| File | Change |
| --- | --- |
| `setup.sh` | constants for the overlay env name, default sibling path, `AGENTS.md`, `skills`, `LOCAL.md`; resolve the overlay dir once to an absolute path without `..`; create the folder and its `skills/` on a real `link` when absent; always pass `--custom-dir <resolved>` to `render_one`'s renderer call; in `link_tool`, after a tool's repo entries, run a custom phase: scan overlay skill names against repo skill names for all named tools first (collision → exit 1, no custom links written), then link `LOCAL.md` (opencode, claude) and the skill entries (all three) by their own rule, not through `link_one` (whose missing-source check would exit 2); a symlink under the overlay is "ours" for in-place replacement in the repo pass, is never group-filtered, and is removed only when its source is gone; bash 3.2 only (MOD-0003) |
| `scripts/render-configs.py` | `--custom-dir DIR`; resolution CLI > `CUSTOM_LLM_DIR` > `<repo>/../custom_llm`, normalised; in `compose_codex`, rewrite the `developer_instructions` assignment through the TOML string encoder with general text + `"\n\n"` + trimmed overlay `AGENTS.md` when the file exists and is non-empty (one assignment, no raw append); no `${NAME}` expansion; no change to other tools, markers, modes, or `--verify` |
| `opencode/opencode.jsonc` | add `"instructions": ["~/.config/opencode/LOCAL.md"]` |
| `claude/CLAUDE.md` | add final line `@~/.claude/LOCAL.md` |
| `tests/harness.py` | add `custom_llm` to `SNAPSHOT_ROOTS` |
| `tests/test_overlay.py` | new module, block L cases T-0200…T-0217 |
| `README.md`, `CLAUDE.md` | document the overlay folder, `CUSTOM_LLM_DIR`, and the Codex re-render note |

`scripts/setup-ui.sh` needs no change: `setup` and `full` already run `link`.
