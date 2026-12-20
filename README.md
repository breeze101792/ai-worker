# claude-worker

> One source of truth for the agent setup shared by opencode, Claude Code, and
> Codex. Agent definitions, commands, skills, and rules live here and are
> symlinked into each tool's home. Each tool's config file is rendered from a
> shared general part plus a per-host model provider profile, so no general
> config file carries a model; only the rendered copy does.

## The three tools

Each tool gets its own directory in this repo. The repo is the source; the
tool's home directory holds symlinks back here for agent files, and the rendered
config file for the tool's settings, which names the model `setup.sh` picked
from `hosts/<host>.jsonc`.

| Tool | Repo directory | Installed to |
|------|----------------|--------------|
| opencode | `opencode/` | `~/.config/opencode/` |
| Claude Code | `claude/` | `~/.claude/` |
| Codex | `codex/` | `~/.codex/` and `~/.agents/skills/` |

What each directory contains:

| opencode | Claude Code | Codex | Content |
|----------|-------------|-------|---------|
| `agents/*.md` | `agents/*.md` | `agents/*.toml` | Agent definitions |
| `commands/*.md` | `commands/*.md` | `skills/*/SKILL.md` | Slash commands (Codex uses skills) |
| `AGENTS.md` | `CLAUDE.md` | `AGENTS.md` | Tool-wide rules and dispatch roster |
| `opencode.jsonc` | `settings.json` | `config.toml` | General tool configuration (no provider, no model) |

Skills are the exception. `skills/<group>/<skill>/SKILL.md` at the repo root is
the single copy, and `setup.sh link` symlinks every skill flat into all three
tools' skill directories. The group folder is a repo-side grouping only — no
tool sees it. A tool's own `skills/` directory holds only skills no other tool
can use: Codex has five, because it has no slash commands and five of the seven
commands need a Codex wrapper (`design`, `docs`, `hire`, `implement`,
`testarch`). `/review` and `/webapp` need none: they load the shared
`review-feature` and `webapp-design` skills directly.

`hosts/<host>.jsonc` sits outside those directories and holds the per-machine
model provider; see [Host profiles](#host-profiles).

## How the tools differ

The three tools do not share a file format, so each tool's agent and command
files are hand-adapted copies of the same content. Skills are the exception:
one copy under `skills/<group>/`, linked flat into all three. Edit the source,
then re-link and restart the tool.

- **opencode** is the richest format and the source of truth for agent design.
  Its agents use YAML frontmatter with `mode`, `permission`, and a markdown body
  that becomes the prompt. It has real primary agents, so the department-head
  primaries (`build`, `plan`, `design`) exist only here. `ai` is the fourth
  primary and the one that is also mirrored, so the other tools can spawn it.
- **Claude Code** agents are markdown with `name`, `description`, and a `tools`
  list. It has no department-head primaries, so the main agent acts as the
  department head for every department. Agents carry no `model` key; they use
  the session's model.
- **Codex** agents are TOML, one file per agent (`name`, `description`,
  `developer_instructions`). Codex has no custom slash commands, so five of the
  seven commands are converted to skills. Agents carry no `model` key; they
  inherit Codex's model.

An agent carries a **model profile**, not a named model. The profile states what
the role needs, so one org definition works across tools whose models differ.
The profiles are `deep` (strongest reasoning), `fast` (low latency, cheap),
`vision` (`fast` plus a hard requirement for image input), and `inherit` (needs
nothing specific; follow the session model). No agent file in any tool carries a
`model` key, so every agent runs the session model; `Models.md` says which kind
of session model each profile needs.

## The org

The agent roster is in `Teams.md` — the single source of truth for who is hired.
Four departments, each headed by a primary agent:

- **`build`** — build department, and the default agent. Owns execution:
  restate the goal, decompose it, dispatch each part to the right specialist,
  collate, and verify. Leads Software, Test, and Hardware.
- **`plan`** — Plan department. Read-only: writes no files. Consults the
  read-only agents only — `explore`, `researcher`, `financial-researcher`,
  `architect`, `challenger`, `code-reviewer`, `firmware-reviewer`,
  `security-reviewer`, and `hardware-engineer` — settles the decision, and hands
  the design work to `design` when the change crosses a boundary, and execution
  to `build`. Leads Research and Critique.
- **`design`** — Design department. Writes `docs/**` only. Turns an agreed
  decision into a build-ready design and mockup, then hands `docs/` to `build`.
  Leads Design.
- **`ai`** — AI department. Owns the agent tools themselves and who works there.

The design stage is conditional. Design is required when the change crosses a
boundary something outside it relies on: a wire or network protocol, a public
API or CLI, a file or data format, a pinout or board interface, or a new
component. A bug fix, an internal refactor, or a change confined behind an
unchanged boundary skips the design stage.

| Department | Teams | Agents |
|------|-------|--------|
| build | Software | `code-reviewer`, `debugger`, `firmware-engineer`, `firmware-reviewer`, `python-engineer`, `security-reviewer`, `web-engineer`, `toolchain-engineer` |
| build | Test | `tester`, `hil-tester` |
| build | Hardware | `hardware-engineer` |
| Plan | Research | `researcher`, `financial-researcher` |
| Plan | Critique | `challenger` |
| Design | Design | `product-designer`, `architect`, `ui-designer` |
| AI | — | `ai` (primary), `harness-engineer`, `recruiter` |

The teams are capability **pools**, not fixed reporting lines. Each primary
draws a virtual team from them. An access matrix in `Teams.md` decides which
primary may dispatch which pool; opencode enforces it through `permission.task`,
while Claude Code and Codex treat it as binding on judgment.

See `Teams.md` for the roster, access matrix, and profiles; `Models.md` for the
model requirement behind each profile; and the `staffing` skill for the hiring
pipeline.

## How to use each tool

The org is the same everywhere, but each tool exposes it differently.

### opencode

- **Primary agents** — press **Tab** to cycle between `build` (default),
  `plan` (read-only), `design` (design docs), and `ai` (AI department).
- **Subagents** — type `@` and the agent name to invoke one directly, e.g.
  `@researcher find the errata for this part`. Primary agents also dispatch
  subagents automatically via the `task` tool.
- **Commands** — type `/` for `implement`, `webapp`, `design`, `review`, `docs`, `hire`, `testarch`.
- **Watch a subagent** — each dispatch runs in a child session. Press
  **Leader+Down** (`session_child_first`) to enter it, **Right**/**Left** to
  cycle children, **Up** (`session_parent`) to return.

### Claude Code

- **Main agent is the department head.** Normal mode does the work; there is no
  `build` agent because the main session plays that role.
- **Planning mode is the Plan department's posture.** Press **Shift+Tab** to toggle plan mode
  (read-only). This is Claude's equivalent of the `plan` agent. Restart-free:
  Claude Code watches `~/.claude/agents/` and picks up edits within seconds.
- **Subagents** — type `@` and the name to invoke one, or let the main agent
  delegate with the **Agent** tool (formerly Task).
- **Running as a department head** — `ai` is `mode: primary`, which
  Claude Code ignores, so it stays spawnable there. To address it directly,
  run `claude --agent ai`, or set the `agent` key in
  settings. A per-target `Agent(a, b)` allowlist in `tools` applies only when
  the agent runs as the main thread.
- **Built-in subagents** — **Explore** (read-only codebase search), **Plan**
  (read-only research during plan mode), and **General-purpose**.
- **Commands** — type `/` for `implement`, `webapp`, `design`, `review`, `docs`, `hire`, `testarch`.

### Codex

- **Main agent is the department head.** There are no `build`/`plan`/`design`
  agents;
  the main thread leads and delegates. Built-in agents you can also use:
  `default` (general), `worker` (implementation), `explorer` (read-heavy
  codebase search).
- **Delegation is request-driven.** Codex spawns subagents when you ask
  directly or when `AGENTS.md` or a skill asks for it. Example prompts:
  - `Spawn one agent per point, wait for all of them, and summarize each result.`
  - `Delegate this in parallel: one agent for the firmware change, one for the
    Python host tool.`
- **Custom agents** live in `~/.codex/agents/*.toml` (personal) or
  `.codex/agents/*.toml` (project). Each file needs `name`, `description`, and
  `developer_instructions`. A custom agent named after a built-in overrides it.
- **Inspect threads** — run `/agent` in the CLI to switch between running agent
  threads. App and IDE show a subagents panel with Active and Done lists.
- **Commands are skills** — Codex has no custom slash commands, so `implement`,
  `design`, `review`, `docs`, `hire`, `testarch`, and `webapp` appear as skills
  in the `/` menu.
- **Permissions inherit** — subagents inherit the parent turn's sandbox and
  approval mode. Choose the permission mode under the composer before you
  delegate. Approval requests can surface from a background thread; press `o`
  to open that thread before approving.
- **Global defaults** live in `codex/config.toml`, rendered to
  `~/.codex/config.toml`. It mirrors the opencode posture: no auto-update,
  approval on request, `workspace-write` sandbox with no sandboxed network,
  multi-agent fan-out enabled with a concurrency cap, and full history
  persistence. It sets no model and no provider: the host profile injects them
  at the `# @@HOST_SCALARS@@` marker.

## Setup and sync

`setup.sh` runs on bash 3.2, the system shell on macOS, so `./setup.sh` works
without installing a newer bash. Keep it that way: no `declare -A`, no
`mapfile`, no `[[ -v ]]`.

```bash
# link one tool, naming the host profile that supplies the model provider
bash setup.sh link opencode --host nixlab

# link several, or all
bash setup.sh link opencode,claude,codex --host nixlab

# render just the three config files, or one host profile
bash setup.sh render --host nixlab

# preview without changing anything, or check for drift
bash setup.sh link codex --dry-run --host nixlab
bash setup.sh render --check --host nixlab

# install only one skill group, or several
bash setup.sh link --group core --host nixlab
bash setup.sh link --group core,web --host nixlab

# pull the host profile's ollama models, then link
bash setup.sh all --host nixlab

# check the Claude Code and Codex mirrors against the opencode source
bash setup.sh sync

# copy an opencode agent's body and description into its mirrors
bash setup.sh sync apply <agent> --tool both
bash setup.sh sync list

# the audit is the second half of a sync, not an optional extra
bash setup.sh sync audit

# interactive setup: pick host, tools, groups, and mode; review the command; run it
bash setup.sh
bash setup.sh ui --host nixlab

# print the commands the wizard would offer, then exit (needs no terminal)
bash setup.sh ui --host nixlab --print-plan
```

Run `bash setup.sh` with no arguments on a terminal and it opens the setup UI.
With a pipe, a redirect, or any flag or command word it still runs `all`, so
scripts and `setup.sh --host nixlab --dry-run` keep their old meaning. The UI
is a three-screen menu (choices, review, run) in bash: a framed, coloured
full-screen view, no Python, no extra package. It composes the same `link`/`render`/
`pull`/`all`/`render --check` command you would type, shows it, then runs it in
the foreground. `q` quits. Every choice it can make is one of those commands: it
never writes a file itself.

The screen starts from what is on this machine: a tool is checked when its
binary is on `PATH` or its config directory exists (`~/.config/opencode`,
`~/.claude`, `~/.codex`), and only the `core` skill group is checked. Both are
just the initial selection — change them with the arrow keys and space before
running. `NO_COLOR` turns colour off, a non-UTF-8 locale gets ASCII borders, and it
refuses a terminal narrower than 40 columns or shorter than 8 rows. Moving the
highlight repaints only the two rows it touches, and the frame follows a
terminal resize. `--print-plan` prints the plan for the current
host and group seed, which makes the wizard scriptable and testable without a
terminal. The screens are specified in `docs/ui/screens.md`.

`sync audit` is mandatory after every `apply` (`apply` audits every named agent
for you). It fails on the two mistakes a copy can carry: a frontmatter key that
belongs to another tool's format — `mode` or `permission` in a Claude Code
mirror — and a `model` key or a model ID. No agent file pins a model; the host
profile supplies it.

`HOST_PROFILE=nixlab` replaces `--host nixlab` on every command. A render with
no host over a machine that already has a host profile installed is refused
(exit 2): a forgotten `--host` must not strip the provider out of a working
setup. Pass `--host none` to downgrade on purpose.

A standalone overlay folder adds this machine's own prompt text and skills
without adding them to this repo. It defaults to `../custom_llm`; set
`CUSTOM_LLM_DIR` to point elsewhere.

```
custom_llm/
├── AGENTS.md                 extra system-prompt text
└── skills/<name>/SKILL.md    one directory per personal skill
```

`setup.sh link` links the prompt to `~/.config/opencode/LOCAL.md` and
`~/.claude/LOCAL.md`, and links every `skills/` entry flat into all three skill
directories, beside the shared ones. opencode and Claude read the prompt through
one fixed include each (`instructions` in `opencode.jsonc`, `@~/.claude/LOCAL.md`
in `claude/CLAUDE.md`); Codex has no file include, so the renderer appends the
text to `developer_instructions` and you must run `setup.sh render --host <host>`
again after editing it. The first `setup.sh link` creates the folder and its
`skills/` when they are absent; it writes nothing else. A skill name that
collides with a repo skill stops the run with exit 1.

Skills and commands are grouped. The group is a directory under `skills/`:
`core` holds the skills that work anywhere and every command except `/webapp`,
`web` holds `webapp-design` and `/webapp`, and `nas` holds the skills that call
a service running on the NAS. The default is `all`. Run
`bash setup.sh list-groups` for the members.

`setup.sh link` is safe to re-run. It replaces a stale symlink, backs up a real
file to `<path>.bak` the first time, and re-renders the three config files. A
re-rendered config is disposable: edit `hosts/<host>.jsonc` or the general file,
never the installed copy. Adding agent files needs no script change — it
symlinks whole directories.

After linking, **restart the tool**. Configuration is read once at startup, so
new agents and rules only appear after a restart.

## Host profiles

A host profile is the only file in this repo that names a model provider or a
model ID. One file per machine, `hosts/<host>.jsonc`. The general config files
(`opencode/opencode.jsonc`, `claude/settings.json`, `codex/config.toml`) hold
only settings that are the same everywhere.

```jsonc
{
  "pull": ["deepseek-v4.1-flash:1214-cloud"],   // models `setup.sh pull` fetches
  "opencode": { "model": "ollama/…", "provider": { … }, "policies": [ … ] },
  "claude": { "env": { "ANTHROPIC_BASE_URL": "…", "ANTHROPIC_DEFAULT_SONNET_MODEL": "…" } },
  "codex": { "model": "…", "model_provider": "…", "model_providers": { … } }
}
```

Each section holds that tool's own config keys verbatim. `hosts/nixlab.jsonc`
and `hosts/ollama.jsonc` are the working examples; copy one and edit the
endpoints for a new machine, then `bash setup.sh render --host <new>`.

`scripts/render-configs.py` composes and installs:

1. merge the host section over the general file;
2. validate the result — JSON/TOML parse, plus a structural check of the
   profile (unknown keys and wrong types are errors, not silent drops);
3. for opencode, load the composed file with the real binary in a throwaway
   `HOME`/`XDG` tree, so a bad render cannot break a running session;
4. rename a hand-written target to `<target>.bak` (never overwriting an
   existing backup), then replace the target atomically;
5. skip the write when the composed text is unchanged.

No host profile means no provider and no model: each tool falls back to its own
default. A hostless render over a machine that already has a host profile
installed is refused (exit 2), so a forgotten `--host` cannot strip the
provider; `--host none` downgrades on purpose.

A string may reference the environment, `"${ANTHROPIC_AUTH_TOKEN}"`, and the
renderer expands it — an unset variable is an error, not an empty token.
`hosts/` is committed, so keep a real token out of the file and export it in
the shell that runs the tool. Review `git diff hosts/` before committing.

## Editing workflow

`Teams.md` and `Models.md` are repo documents for the user; no tool reads them.
The files installed into each tool are what agents read at runtime.

1. Edit the roster in `Teams.md` if the change affects who is hired.
2. Edit the file in the repo — for agents, start with `opencode/agents/*.md`.
3. Propagate the body and description to the mirrors:
   `bash setup.sh sync apply <agent> --tool both`. Add `--dry-run` first and
   read the diff; a body difference means someone edited a mirror by hand.
4. Audit the mirrors — mandatory, and `apply` runs it for you:
   `bash setup.sh sync audit` fails on another tool's frontmatter key
   (`mode`, `permission`, `model`) or a model ID from a host profile.
5. Update the dispatch tables in each tool's rules file.
6. Run `bash setup.sh link --host <host>` and restart the affected tools.

`CLAUDE.md` (repo root) has the detailed sync rules per tool.

## Foundation

`foundation/` holds shared context documents — user profile, tool notes, a
bootstrap sequence, and detailed instruction files under `foundation/instructions/`.
These are reference material, not tool config.

## Tech stack

- Plain Markdown and TOML (no build step)
- Shell (`setup.sh`) for linking agent files and installing rendered configs
- Ollama for local models
