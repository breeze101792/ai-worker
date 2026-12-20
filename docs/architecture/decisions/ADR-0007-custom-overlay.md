# ADR-0007 — Host-local overlay in `../custom_llm` with native includes

**Status:** accepted; implemented

## Context

The user asked for host-specific information to reach the system prompt, and
wanted the files to live in a standalone folder outside this repository —
`../custom_llm` — holding a system prompt and personal skills.

Facts established against the installed tools (researcher, 2026-12-20):

- opencode 2.2.1 top-level `instructions` is an array of file paths; `~/` is
  expanded from home; a missing file is skipped, not an error.
- Claude Code 2.1.223 `~/.claude/CLAUDE.md` supports `@~/path` imports; a
  missing imported file is silently skipped.
- Codex 0.146.0 has no second global instruction file and no file include for
  `developer_instructions`; `AGENTS.override.md` replaces `AGENTS.md` instead
  of adding to it. `developer_instructions` is injected as a separate
  developer message alongside `AGENTS.md`.

## Decision

1. **One standalone folder, no dependency from it to this repo.**
   `custom_llm/AGENTS.md` and `custom_llm/skills/<name>/SKILL.md`. Default
   location `<repo>/../custom_llm`, override `CUSTOM_LLM_DIR` (and
   `--custom-dir` for the renderer). Absent is a no-op.
2. **Native includes, general docs stay symlinks.** Add one fixed reference per
   tool to the general sources: opencode `instructions` array and Claude's
   `@~/.claude/LOCAL.md` line. `setup.sh link` symlinks `<overlay>/AGENTS.md`
   to `~/.config/opencode/LOCAL.md` and `~/.claude/LOCAL.md`. Missing include
   files are skipped by both tools, so the hooks can live in the shared files.
   The overlay path is normalised to an absolute path, and `setup.sh` passes
   its resolved folder to the renderer as `--custom-dir`, so a symlinked repo
   checkout cannot make the two processes read different folders.
3. **Codex gets the text at render time.** `render-configs.py` reads
   `<overlay>/AGENTS.md` and appends it to the general `developer_instructions`
   value after one blank line, rewriting the assignment through the TOML
   string encoder so any markdown stays valid TOML. It is part of `--check`
   and `--dry-run`, so drift is detected like any other rendered value.
4. **Skills link flat into all three skill directories** beside the repo
   skills, not filtered by `--group`. A name collision with a repo skill is an
   error (exit 1), not an overwrite. Links pointing into the overlay are
   removed when stale; foreign links and real files keep the IF-0001a rules.

## Alternatives rejected

| Alternative | Why rejected |
| --- | --- |
| Renderer composes `AGENTS.md`/`CLAUDE.md` from general + host file | Replaces the live symlinks with copies, so every edit to the shared docs needs a re-render; forces the renderer's one-target-per-tool model to carry a second target, a non-JSON marker, per-kind modes, and a separate verify path. |
| Overlay owns its own installer | Still needs both fixed include hooks and the Codex render-time append from this repo, so the user would run two commands and the two can drift. |
| Put the text in `hosts/<host>.jsonc` | Markdown prose in JSONC strings; mixes tool config with prompt text; the folder could not be standalone or reused across hosts. |
| Per-tool copies of the overlay folder | Duplicates the prompt three ways; edits land in one tool only. |
| Use Codex `AGENTS.override.md` | It suppresses `AGENTS.md` on that machine instead of adding to it. |
| A new opencode plugin that pushes the prompt in `context` | Works for opencode only; misses Claude and Codex; runs on every model request instead of once at load. |

## Consequences

- The shared `AGENTS.md`/`CLAUDE.md` remain live symlinks.
- opencode and Claude pick up overlay prompt edits at next start (they skip the
  include while it is missing or dangling, assumption A-6); Codex needs
  `setup.sh render --host <host>` or `setup.sh link <tool> --host <host>`.
- A bare `setup.sh link` touches opencode only, so `claude` and `codex` must be
  named to get their overlay links.
- The overlay folder is not created or versioned by this repo.
- The sandbox grows one snapshot root, `<sb>/custom_llm/`, so a case can place
  an overlay at the default location and prove no-write.
