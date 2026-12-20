---
name: staffing
description: The AI department's hiring playbook. Use when interviewing the user about hiring agents, recruiting new team members, generating a new agent (opencode, Claude Code, or Codex), or validating agent files. Load this skill before creating, editing, or reviewing any agent definition.
---

# Staffing — The Agent Company

This is the constitution of the user's agent team. It describes the org, how
hiring works, and the exact, validated format every agent file must follow so
each tool (opencode, Claude Code, Codex) starts cleanly.

## Org structure

```
org (user's agent company)
├── build department
│   ├── build (primary)  head — execution
│   ├── Software
│   │   └── code-reviewer, firmware-reviewer, debugger, security-reviewer,
│   │       firmware-engineer, python-engineer, web-engineer, toolchain-engineer
│   ├── Test
│   │   └── tester, hil-tester
│   └── Hardware
│       └── hardware-engineer
├── Plan department
│   ├── plan  (primary)  head — strategy, read-only
│   ├── Research
│   │   └── researcher, financial-researcher
│   └── Architecture
│       └── architect, challenger
├── Design department
│   ├── design  (primary)  head — design docs, writes docs/ only
│   └── Design
│       └── product-designer, ui-designer
└── AI department
    ├── ai               (primary) head — tooling and hiring: discusses, decides, dispatches
    ├── harness-engineer (subagent) implements agent-tool config and MCP
    └── recruiter        (subagent) writes the hire file
```

The teams are capability **pools**, not fixed reporting lines. Each primary
draws a virtual team from them, governed by an access matrix of which primary
may dispatch which pool. When you hire into a pool, the hire joins every primary
whose matrix grants that pool.

The pools are Research, Software, Critique, AI, Test, Hardware, and Design.
`build` draws all pools; `plan` draws Research and Critique in full, Software
and Hardware in analysis mode only, and only `architect` from Design; `design`
draws Design and Critique in full, Research in full, and Software and Hardware
in analysis mode only; `ai` draws Research and AI. `hardware-engineer` is the
Hardware pool, and it is analysis-class: it reads and reviews hardware and
writes `docs/hardware/`, never source.

Each agent file carries its own mode and permissions in the form its tool uses.
The department-head primaries exist only in opencode; Claude Code and Codex have
no such agents, so their main agent plays every head. No agent file carries a
`model` key; every agent runs the session model. The dispatch tables in each
tool's rules file list who to call. The user's own work is embedded systems and
Python, with personal stock and investment analysis also in scope via
`financial-researcher`; web apps are delegated to `web-engineer` end to end.

The agent files show what is actually installed in each tool — list the agents
directories (glob) before hiring so you never duplicate a role or a name. The
`Subagents` table in AGENTS.md is not a second roster; it is the dispatch roster
the main agent reads to decide who to call. Keep it in sync after every hire.

## Where hires live

| Target tool | Scope | Path |
|-------------|-------|------|
| opencode | Global team (this org repo) | `opencode/agents/<name>.md` |
| opencode | Project team | `<project>/.opencode/agent/<name>.md` |
| Claude Code | Global team (this org repo) | `claude/agents/<name>.md` |
| Claude Code | Project team | `<project>/.claude/agents/<name>.md` |
| Codex | Global team (this org repo) | `codex/agents/<name>.toml` |
| Codex | Project team | `<project>/.codex/agents/<name>.toml` |

Decision rule: when the user is working inside a project (a git repo that is
not this org repo) and wants a role scoped to that project, hire into the
project's agent directory. When the user says "my team", "global", or wants
the role available everywhere, hire into the org repo's directory for the
target tool. When the working directory is the org repo itself, hire into the
org repo's directory.

The org repo can be found by locating `opencode/agents/tester.md` (glob for
it) or by its git remote. Do not hardcode a path; the same repo is reachable
through more than one mount point. Codex reads its agents from
`~/.codex/agents/` and `codex/agents/` holds the repo copies; the link installs
them there.

## Valid Claude Code agent file

An agent file `<name>.md` lives in an agents dir. It has YAML frontmatter +
a body. The body becomes the agent's system prompt.

```markdown
---
description: What the agent does and when to use it. One to two sentences.
mode: subagent
tools: Read, Grep, Glob, Write, Edit, Bash, Agent
---

You are <name>. Write the full role definition here: job, boundaries, workflow,
guardrails.
```

Frontmatter fields (Claude Code schema):

- `description` — required. One to two sentences, front-load the trigger
  keywords. Written to help other agents decide when to use it.
- `model` — forbidden. An agent file never carries a `model` key, so every
  agent runs the session model. There is no profile to choose and no alias to
  pin.
- `mode` — optional. `subagent` (= launched via Agent/task tool) is the safe
  default. `primary` for a selectable agent.
- `tools` — optional comma-separated string restricting which tools the agent
  may use. Omit to grant the default toolset. To restrict a reader, list only
  `Read, Grep, Glob`. To allow a writer, add `Write, Edit, Bash`.
- No `permission` or `prompt` keys — the body is the prompt.

## Valid opencode agent file

```markdown
---
description: What the agent does and when to use it. One to two sentences.
mode: subagent
permission:
  edit: deny
---

You are <name>. Write the full role definition here.
```

Frontmatter fields (opencode schema): `name, variant, description,
mode, hidden, color, steps, options, disable, temperature, top_p, permission`.
`permission` is a flat action or `{tool: action}` map, e.g. `edit: deny` for
pure readers. Do NOT put a `prompt` key — the body is the prompt. Do NOT put a
`model` key either: no agent file pins a model, so every agent runs the session
model.

## Valid Codex agent file

A Codex custom agent `<name>.toml` is a TOML file, one agent per file:

```toml
name = "name"
description = "What the agent does and when to use it. One to two sentences."
developer_instructions = """
You are <name>. Write the full role definition here: job, boundaries, workflow,
guardrails.
"""
```

Fields (Codex schema):

- `name` — required. The agent name Codex uses when spawning it. Match the
  filename.
- `description` — required. One to two sentences, front-load the trigger
  keywords.
- `developer_instructions` — required. The body of the role definition.
- `model`, `model_reasoning_effort`, `sandbox_mode`, `mcp_servers.<id>` — optional
  keys. Omit `model`: no agent file pins a model, so the session model runs the
  agent, and the profile stays a note in `Models.md`.
- No `mode`, `permission`, or `prompt` key — those are opencode concepts.
  `developer_instructions` IS the instructions.

## Hire workflow (the recruiting pipeline)

A hire is not one file. It is a source agent file, two mirrors, three roster
rows, a matrix entry, a profile row, and every dispatch list that names the
role. Miss one and the hire is either invisible or dispatchable when it should
not be. Do all of it in one pass.

1. **Interview.** `ai` talks to the user: what are they building, what is
   stuck, which team member is missing. Ground it in the current project
   (manifests, source), `foundation/USER.md`, and the existing agents. Never
   invent a tool or permission the user did not mention.
2. **Propose.** Deliver the hire as a shortlist: name, role, mode,
   permissions, location (project or global), and the job description that
   becomes the body. Check the existing agent files first — no duplicate names,
   no duplicate roles.
3. **One-click approval.** Put the shortlist in a `question` tool call with a
   single approve option. Write no file before that click. If the user rejects
   with edits, adjust and re-confirm exactly once, then proceed.
4. **Generate the source.** `ai` hands the approved shortlist to `recruiter`,
   which writes `opencode/agents/<name>.md`. For a global hire, the two mirrors
   are written in the same pass — `setup.sh sync` updates existing mirrors but
   never creates a missing one:
   - `claude/agents/<name>.md` — `name`, `description`, a `tools:` line, then
     the same body.
   - `codex/agents/<name>.toml` — `name`, `description`,
     `developer_instructions`.
5. **Validate.** YAML parses on every markdown file and `tomllib` on the TOML.
   `description` present on all three. No `prompt` key. No `model` key anywhere.
   File name equals the agent name. The body text matches across the three
   copies.
6. **Introduce the hire.** Add one row to the owning table in all three rules
   files: `opencode/AGENTS.md`, `claude/CLAUDE.md`, and `codex/AGENTS.md`. Row
   shape: name, what it does, purpose, use when — kept consistent with the hire
   file's `description`. For a project hire, the project's own `AGENTS.md` is
   the only roster. `recruiter` never writes roster rows.
7. **Wire the access matrix.** Three places change together:
   - `Teams.md` — the org tree, the pool membership table, the department
     roster table, and the permission table.
   - `opencode/opencode.jsonc` — the `permission.task` block of every primary
     that must not dispatch the hire.
   - `opencode/agents/ai.md` — the same deny entries in the inline
     `permission.task` list.

   `build` needs no edit: `"*": "allow"` covers a new agent. `plan` grants
   analysis agents (reviewers, designers, hardware) by omission, so never add
   one there. The grant and its enforcement must not drift apart.
8. **Record the profile.** Add the hire's name to the `Agents` cell of its
   profile row in `Models.md`: `deep`, `fast`, `vision`, or `inherit`. The agent
   file itself carries no `model` key.
9. **Name the hire in every dispatch list.** A hire no dispatcher names is
   never called. Check each of these:
   - `opencode/agents/build.md` — the dispatch target list, and the review step.
   - `opencode/agents/plan.md` and `opencode/agents/design.md` — the consulted
     list in the `description` and in the body, when that head may dispatch the
     role.
   - `README.md` — the department table and the `plan` consultation sentence.
   - The org tree in this skill.
   - `skills/core/project-design/SKILL.md`.
   - Any command or skill that routes work to the role: `review`,
     `implement`, `webapp`, `webapp-design`, `design`, `docs`, `testarch`,
     `review-feature`, in opencode, Claude Code, and Codex form.
   - The dispatcher an `opencode/commands/*.md` pins in its frontmatter. A
     command pinned to an agent that cannot dispatch the hire makes the routing
     rule dead text.
10. **Verify.** `bash setup.sh sync` reports `ok` for the new agent in both
    mirrors, and the hire introduced no new drift. Re-read every file you
    touched. `git status` shows only the files this hire needs.
11. **Report and restart.** Summarise what changed in one short list, then tell
    the user to restart opencode, Claude Code, and Codex — config and agent
    files load once at startup.

### Where a hire must appear

| Surface | What changes |
| --- | --- |
| `opencode/agents/<name>.md` | The hire itself; the source of truth |
| `claude/agents/<name>.md` | Mirror with a `tools:` line |
| `codex/agents/<name>.toml` | Mirror with `developer_instructions` |
| `opencode/AGENTS.md`, `claude/CLAUDE.md`, `codex/AGENTS.md` | One roster row in the owning department table |
| `Teams.md` | Org tree, pool table, roster table, permission table |
| `Models.md` | The profile row's `Agents` cell |
| `opencode/opencode.jsonc` | `permission.task` deny entries |
| `opencode/agents/ai.md` | The same deny entries, inline |
| `opencode/agents/build.md`, `plan.md`, `design.md` | Dispatch target lists |
| `README.md` | Department table, `plan` consultation sentence |
| `skills/core/staffing/SKILL.md` | The org tree in this skill |
| `skills/core/project-design/SKILL.md` | The design dispatch list |
| `opencode/commands/*`, `claude/commands/*`, `codex/skills/*` | Any command or skill that routes work to the role |

## Discover the existing team

The source of truth for who is already hired is the filesystem. Before
proposing or writing:

- Glob for agent files: `**/.claude/agents/**/*.md`, `claude/agents/*.md`,
  `**/.opencode/agent/**/*.md`, `**/.opencode/agents/**/*.md`,
  `**/.codex/agents/**/*.toml`, `codex/agents/*.toml`, and the org repo's
  `opencode/agents/*.md`.
- Read the `name`, `description`, and `mode` of the members you find (e.g.
  `tester`, `ai`, `recruiter` already exist — never rehire them).

Hires awaiting a restart exist only as files too — there is no separate state.

## Guardrails / hire checklist

- Load this skill first when hiring or reviewing an agent.
- A hire is registered in every surface in the table above, in one pass. A file
  left behind is a bug, not a follow-up.
- List the existing agent files before proposing — no duplicates.
- Never overwrite an existing agent file without asking.
- When the hire joins a pool, update the access matrix in `Teams.md`, the
  `permission.task` blocks in `opencode/opencode.jsonc`, and the inline
  `permission.task` deny list in `opencode/agents/ai.md` together — all three
  in the same pass. `build` needs no edit (`*: allow` covers a new agent);
  `design` grants the designers, reviewers, and hardware agents by omission;
  `plan` grants the reviewers and hardware agents by omission and denies
  `product-designer` and `ui-designer` explicitly.
- Claude Code: no `model` key and no `permission`/`prompt` keys; `tools` is a
  comma-separated list.
- opencode: `mode` in `primary|subagent|all`; no `model` key; `description`
  present; `prompt` never a frontmatter key.
- Codex: `name`, `description`, and `developer_instructions` all present; no
  `mode`, `permission`, or `prompt` key; `tomllib` parses the file.
- All three: filename = agent name (hyphen-separated) for the markdown formats;
  YAML parses (no unquoted `#`/`:`, consistent indentation, quotes on values with
  special chars).
- Subagents run with the task tool by the main agent — keep their scope: one
  staff role, do one job per member.
- Never add personal debate; the user said plain English only.
- Do not fabricate tools or permissions that don't exist in the config —
  default to the minimal toolset when in doubt.
