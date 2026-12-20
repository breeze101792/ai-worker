# Models

A note on how this org thinks about models. This is a document, not config — no
tool reads it and nothing generates from it. No agent file in opencode, Claude
Code, or Codex carries a `model` key, so nothing pins a model. Every agent runs
the session model.

Where a model *is* named: `hosts/<host>.jsonc`. One file per machine holds that
machine's provider endpoints, its model IDs, and the model each tool should use.
`setup.sh render --host <host>` composes it into each tool's config. No general
config file, skill, or agent file names a model.

## Profiles

An agent does not name a model. It names a **profile**. A profile is a
requirement note on the role — a cost/latency tier plus required capabilities —
and it does not select a model by itself. The session runs the agent, so one org
definition works across opencode, Claude Code, and Codex.

| Profile | Tier | Requires | Model requirement | Agents |
| --- | --- | --- | --- | --- |
| `deep` | deep | tool_call | the largest reasoning model the host offers | `architect`, `debugger` |
| `fast` | fast | tool_call | the host's default model | `code-reviewer`, `harness-engineer`, `tester`, `recruiter`, `researcher`, `product-designer` |
| `vision` | fast | tool_call, vision | a fast model that accepts images | `ui-designer`, `hardware-engineer` |
| `inherit` | — | — | none: the session model | `ai`, `build`, `plan`, `challenger`, `security-reviewer`, `firmware-engineer`, `firmware-reviewer`, `python-engineer`, `web-engineer`, `toolchain-engineer`, `hil-tester`, `financial-researcher` |

These are requirements, not picks: they say which kind of session model suits
each profile. Which concrete model satisfies it is the host's business.

- **`deep`** — strongest reasoning; slow is acceptable. On `nixlab` that is
  `ollama/glm-5.3-flash:cloud`, the largest reasoning model on the NAS.
- **`fast`** — low latency and cheap. On `nixlab` the host profile's default,
  `ollama/deepseek-v4.1-flash:1214-cloud`, covers it.
- **`vision`** — `fast` plus a hard requirement for image input. It exists as a
  guard: if the session model is a text-only one, the pick is visibly wrong
  instead of silently handing `ui-designer` a model that cannot see.
- **`inherit`** — needs nothing specific. The agent follows the session model
  whatever it is.

### `deep` is expensive — spend it carefully

A large reasoning model is the slowest and most expensive choice on the NAS, so
a `deep` session costs the most. Only two agents carry `deep`, and both must
earn it:

- Give a `deep` agent the hard problem: the reasoning, the root cause, the
  architecture decision. That is what the cost buys.
- Do not give it mechanical work. Reproducing by hand, running the build,
  formatting, copying files, or repeating a command until something happens are
  not `deep` jobs. Route those to a `fast` or `inherit` agent, or do them in the
  main session.
- Do not add a third `deep` agent without a concrete reason. Every other role
  runs on `fast` or `inherit`, and that is deliberate.
- `debugger` diagnoses only. It names the failing file and line and the
  suggested fix; the owning engineer applies the change. Do not let the
  expensive model do the repair work.

## Per-tool resolution

Each host profile names one model per tool, because the three tools take the
model in three different places:

| Tool | Host profile key | Lands in |
| --- | --- | --- |
| opencode | `opencode.model` | `~/.config/opencode/opencode.jsonc` |
| Claude Code | `claude.env.ANTHROPIC_DEFAULT_*_MODEL` | `~/.claude/settings.json` |
| Codex | `codex.model` + `codex.model_provider` | `~/.codex/config.toml` |

An agent never names a model, so this table is the whole resolution. No agent
file has to change when a host or a model changes.

## Applying a change

`Teams.md` is the roster we edit first. From there the change flows outward:

1. Edit the affected row in `Teams.md` (roster). Pick a profile.
2. Leave the model out of every agent file. No `model` line in opencode, no
   `model` key in Claude Code or Codex. The profile stays a note in the roster
   and the role description.
3. Propagate the body and description to the mirrors:
   `bash setup.sh sync apply <agent> --tool both`.
4. Update the dispatch tables in each tool's rules file
   (`opencode/AGENTS.md`, `claude/CLAUDE.md`, `codex/AGENTS.md`).
5. Run `bash setup.sh link --host <host>` and restart the affected tools.

Changing which model a host uses is a separate edit in one place: `hosts/<host>.jsonc`,
then the same `setup.sh render --host <host>`.

## Capabilities

Capabilities come from the backend (`GET /api/tags` → `capabilities`). A model
that accepts images needs `"attachment": true` in its record under
`hosts/<host>.jsonc` → `opencode.provider.<id>.models.<model>`, which is what
tells opencode to send image parts to it.

## Available models

The catalog for a host is its profile, `hosts/<host>.jsonc`, under
`opencode.provider`. List what a host actually resolves with `opencode models`
after a render. There is no copy of that catalog in this document, because a
second copy is a second thing to keep true.
