# Models

A note on how this org thinks about models. This is a document, not config — no
tool reads it and nothing generates from it. No agent file in opencode, Claude
Code, or Codex carries a `model` key, so nothing pins a model. Every agent runs
the session model. The concrete model IDs live in `opencode/opencode.jsonc` and
in the `## Available models` table below.

## Profiles

An agent does not name a model. It names a **profile**. A profile is a
requirement note on the role — a cost/latency tier plus required capabilities —
and it does not select a model by itself. The session runs the agent, so one org
definition works across opencode, Claude Code, and Codex.

| Profile | Tier | Requires | Session model to pick | Agents |
| --- | --- | --- | --- | --- |
| `deep` | deep | tool_call | `ollama/glm-5.3-flash:cloud` (largest reasoning model on the NAS) | `architect`, `debugger` |
| `fast` | fast | tool_call | `ollama/deepseek-v4.1-flash:1214-cloud` (root default) | `code-reviewer`, `harness-engineer`, `tester`, `recruiter`, `researcher`, `product-designer` |
| `vision` | fast | tool_call, vision | `ollama/deepseek-v4.1-flash:1214-cloud` (accepts images) | `ui-designer`, `hardware-engineer` |
| `inherit` | — | — | session model | `ai`, `build`, `plan`, `challenger`, `security-reviewer`, `firmware-engineer`, `firmware-reviewer`, `python-engineer`, `web-engineer`, `toolchain-engineer`, `hil-tester`, `financial-researcher` |

These are picks, not pins: they say which session model suits each profile.

- **`deep`** — strongest reasoning; slow is acceptable. Pick
  `ollama/glm-5.3-flash:cloud`, the largest reasoning model on the NAS, when you
  run one of these agents.
- **`fast`** — low latency and cheap. Pick `ollama/deepseek-v4.1-flash:1214-cloud`,
  the root default.
- **`vision`** — `fast` plus a hard requirement for image input. Pick
  `ollama/deepseek-v4.1-flash:1214-cloud`, which accepts images. It exists as a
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

There is nothing to resolve per tool. No tool pins a model, so every profile
runs on the session model in opencode, Claude Code, and Codex alike.

## Applying a change

`Teams.md` is the roster we edit first. From there the change flows outward:

1. Edit the affected row in `Teams.md` (roster). Pick a profile.
2. Leave the model out of every agent file. No `model` line in opencode, no
   `model` key in Claude Code or Codex. The profile stays a note in the roster
   and the role description.
3. Mirror the change to `claude/agents/` and `codex/agents/` in their formats.
4. Update the dispatch tables in each tool's rules file
   (`opencode/AGENTS.md`, `claude/CLAUDE.md`, `codex/AGENTS.md`).
5. Run `bash setup.sh link` and restart the affected tools.

There is no stamp step and no generator. No agent file carries a model; these
tables record what each role needs, and `opencode/opencode.jsonc` holds the
concrete model IDs.

## Capabilities

Capabilities come from the backend (`GET /api/tags` → `capabilities`).

| Model | Capabilities |
| --- | --- |
| `ollama/deepseek-v4.1-flash:1214-cloud` | tool_call, reasoning, vision |
| `ollama/glm-5.3-flash:cloud` | tool_call, reasoning, vision |

`deepseek-v4.1-flash` is the default and accepts images;
its model record in `opencode.jsonc` sets `"attachment": true` so opencode sends
image parts to it.

## Available models

Defined under `provider.ollama`, `provider.macllama`, `provider.strata`, and
`provider.strata-lan` in `opencode.jsonc`.

### ollama (NAS, `http://10.31.1.9:30068/v1`)

| Model ID | Context | Output |
| --- | --- | --- |
| `deepseek-v4.1-flash:1214-cloud` | 1048576 | 32768 |
| `glm-5.3-flash:cloud` | 1000000 | 131072 |
| `qwen3.8:latest` | 131072 | 8192 |
| `gemma4:12b-it-qat` | 262144 | 16384 |
| `gemma4:e2b` | 131072 | 16384 |
| `inkling-2-mini:latest` | 1048576 | 16384 |
| `qwen3.8:27b-mtp-q4_K_M` | 262144 | 16384 |

### macllama (Mac, `http://10.31.6.118:51434/v1`)

| Model ID | Context | Output |
| --- | --- | --- |
| `qwen3.8:27b-mlx` | 131072 | 16384 |
| `qwen3.6:35b-mlx` | 131072 | 16384 |

### strata (localhost, `http://127.0.0.1:8080/v1`)

| Model ID | Context | Output |
| --- | --- | --- |
| `qwen3.8-flash-next-iq2_xs` | 131072 | 8192 |

### strata-lan (LAN, `http://10.31.4.5:8080/v1`)

| Model ID | Context | Output |
| --- | --- | --- |
| `qwen3.8-flash-next-iq3_s` | 131072 | 8192 |
