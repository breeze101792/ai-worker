# CLAUDE.md

> Project rules and how agent configuration syncs across agent tools.

## Agent config sync

Agent definitions live in this repo and are symlinked into each tool's home so
one source stays in sync across Claude Code and opencode. Each tool's config
file is rendered instead: a general part here plus `hosts/<host>.jsonc` for the
model provider, composed by `setup.sh render`.

| Tool | Repo source | Installed to |
| --- | --- | --- |
| Claude Code | `claude/agents`, `claude/commands`, `claude/CLAUDE.md`, `claude/settings.json` + `hosts/<host>.jsonc` | `~/.claude/...` |
| opencode | `opencode/agents`, `opencode/commands`, `opencode/AGENTS.md`, `opencode/opencode.jsonc` + `hosts/<host>.jsonc` | `~/.config/opencode/...` |
| Codex | `codex/agents` (TOML, converted from opencode), `codex/skills` (commands converted to skills), `codex/AGENTS.md`, `codex/config.toml` + `hosts/<host>.jsonc` | `~/.codex/agents`, `~/.agents/skills`, `~/.codex/AGENTS.md`, `~/.codex/config.toml` |

Skills live once, under `skills/<group>/`, and every tool links the same skills
flat into its own skill directory. Only Codex adds its own, under
`codex/skills/`, because it has no slash commands.

A standalone overlay folder, default `../custom_llm` (`CUSTOM_LLM_DIR`
overrides), adds machine-local prompt text and skills without touching this
repo. It holds `AGENTS.md` and `skills/<name>/SKILL.md`. `setup.sh link` links
the prompt to `~/.config/opencode/LOCAL.md` and `~/.claude/LOCAL.md`, and the
skills flat into all three skill directories; the renderer appends the prompt
to the Codex `developer_instructions`. The include hooks are the `instructions`
array in `opencode/opencode.jsonc` and the final `@~/.claude/LOCAL.md` line in
`claude/CLAUDE.md`. A missing overlay is a no-op; Codex needs another render
after the prompt changes. The first `link` creates the folder and `skills/` if
they are absent; `render` and `--dry-run` never do. Design:
`docs/requirements/features/custom-llm.md`.

### Sync command

Run from this repo:

```bash
bash setup.sh link --host <host>
```

Link only one tool with `bash setup.sh link claude --host <host>`, `bash setup.sh
link opencode --host <host>`, or `bash setup.sh link codex --host <host>`.
`<host>` names a profile in `hosts/`; without it, `HOST_PROFILE` is used, and
with neither the configs render with no provider and no model. Add `--dry-run`
to preview and `--check` (on `render`) to report drift. `setup.sh all --host
<host>` also pulls that host profile's ollama models before linking.

Skills and commands are split into groups: `core` holds the skills that work
anywhere and every command except `/webapp`, `web` holds `webapp-design` and
`/webapp`, and `nas` holds the skills that call a service running on the NAS.
Select groups at link time with `--group core,web` or `--group=web`, or set
`SKILL_GROUP=web`; the default is `all`. A command and the skill it loads stay in
the same group, so deselecting one drops both. Run `bash setup.sh list-groups`
to see the members.

### Agent mirror sync

`opencode/agents/` is the source of truth; `claude/agents/` and
`codex/agents/` are hand-adapted copies. `setup.sh sync` reports where a copy
has drifted from its opencode agent, and propagates the body and description
when asked:

```bash
bash setup.sh sync                            # drift report, exit 1 if any
bash setup.sh sync apply <agent> --dry-run    # show what would change
bash setup.sh sync apply <agent>              # copy body + description
bash setup.sh sync list                       # per-agent mirror state
```

It copies only the body and the `description`; `mode` and `permission` stay as
each format needs them, and it never creates a mirror file or renames one.
`build`, `plan`, and `design` are opencode-only, so they have no mirror by
design. `ai` is a primary too, and it is mirrored: Claude Code and Codex ignore
opencode's `mode: primary`, so they can still spawn it.

The audit is the second half of a sync, and it is mandatory. `apply` runs it
over every named agent after writing, `check` folds it into the report, and
`audit` runs it alone:

```bash
bash setup.sh sync audit
```

It fails on two things a copy can carry: a frontmatter key that belongs to
another tool's format — `mode` or `permission` in a Claude Code mirror — and a
`model` key or a model ID that a host profile names. No agent file pins a model,
in any tool: the host profile supplies it at render time. It also reports,
without failing, a body phrase that names one tool's mechanism, such as the
`task` tool or `spawn_agent`; a reader judges those, because `harness-engineer`
names `opencode.jsonc` on purpose.

The agent bodies are tool-neutral, so all three copies of an agent share one
body. Only the frontmatter differs per tool: `description` is shared, plus
`mode`/`model`/`permission` for opencode, `tools` for Claude Code, and `name`
and `developer_instructions` for Codex. A new divergence means someone edited a
mirror by hand — run the check and read the diff before you apply, and fix the
source instead of the mirror.

Codex has no agent format matching the opencode/claude markdown, so `codex/` is a
hand-adapted copy synced via setup.sh:

- `codex/agents/*.toml` — one TOML per agent (`name`, `description`,
  `developer_instructions`). Use `bash setup.sh sync` to propagate an opencode
  agent's body and description; Codex reads only its own `.toml` agents, not
  opencode `.md`. No agent file in any tool carries a `model` key.
- `codex/skills/` — the skills only Codex uses. Codex CLI has no custom
  slash-command format, so it carries the opencode *commands* `docs`, `design`,
  `hire`, `implement`, and `testarch` as skills (`<name>/SKILL.md` with
  `name`+`description`), and they appear in its `/` menu. The shared skills do
  not live here: `skills/<group>/` holds them once and `setup.sh link` installs
  each one flat into `~/.agents/skills`, Codex's USER skill dir (symlinks
  followed), beside the per-tool entries.
- `codex/AGENTS.md` — adapted from opencode: `task` tool → Codex `spawn_agent`,
  `explore`/`general` → built-in `explorer`; install to `~/.codex/AGENTS.md`.

Edit an agent, command, skill, or `CLAUDE.md`/`AGENTS.md` file in the repo source,
then re-run the link and **restart** the affected tool for changes to load —
config is read once at startup.

The shared skills (`staffing`, `private-search`, `project-design`,
`review-feature`, `webapp-design`) live only under `skills/<group>/`. They are
tool-neutral, so one copy serves all three; edit it once and re-link.

`SKILL-LIST.md` at the repo root indexes every skill and command in this repo,
per tool. It is not a skill and is never loaded. Adding, renaming, or removing a
skill or command must update that index in the same change, or the index is
stale.

## Coding rules

1. **Git commit only with user approval.** Run `git commit` only after the user has explicitly recognized the result of your work. Wait for confirmation before committing. Write a descriptive commit message with a body, not a one-line summary.
2. **Never run `git push`.** Do not run `git push`, `git push --force`, or any other command that publishes commits to a remote. Pushing is always the user's action.
3. **Follow the project's coding convention.** Match the style the project already uses. For example, adopt the Linux kernel coding style in Linux code and Zephyr's conventions in Zephyr code. When in doubt, mirror nearby files.
4. **Group declarations.** Put variable and `#define` declarations in their own dedicated area, separate from executable logic, rather than scattering them mid-function or mid-file.
5. **No hard-coded values.** Do not hard-code magic numbers, strings, or conditions directly in code. Extract them into named constants, configuration, or parameters.
6. **Comment only when needed.** Add a code comment only when the code cannot explain itself — a non-obvious reason, a constraint, or a workaround. Keep it to one or two lines. Never restate what the code does.

## Rules

1. **Plain English.** Write markdown files in concise, accurate, plain English: short declarative sentences, no metaphors, specific words over general ones.
2. **English responses.** All communication with the user must be in English. Never respond in Chinese or any other language.

## User

The user is Shaun, an embedded systems engineer. Weigh embedded concerns — hardware constraints, firmware, real-time behavior, toolchains, debugging on target — when he asks for help. Keep code focused on embedded systems unless he says otherwise. The user has ADHD. Write only what he must know and what he must answer. Keep every reply short and direct: no preamble, no filler, no tangents, and no extras he did not ask for. Put any question on its own line and stop after it.
