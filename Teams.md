# Teams.md

> The agent company roster. This is the single source of truth for who is hired across opencode, Claude Code, and Codex. Agent definitions live in `opencode/agents/*.md` and are mirrored to `claude/agents/*.md` and `codex/agents/*.toml`.

## Org structure

```
org (user's agent company)
├── build department
│   ├── build (primary)  head — execution: decompose, dispatch, collate
│   ├── Software
│   │   ├── code-reviewer      (subagent) read-only diff review, non-firmware
│   │   ├── debugger           (subagent) root-cause diagnosis only, no fix
│   │   ├── firmware-engineer  (subagent) C, C++, and Rust on embedded targets
│   │   ├── firmware-reviewer  (subagent) read-only firmware review, C/C++/Rust
│   │   ├── python-engineer    (subagent) Python apps, tools, automation
│   │   ├── security-reviewer  (subagent) security review of code and designs
│   │   ├── web-engineer       (subagent) full-stack web, autonomous
│   │   └── toolchain-engineer (subagent) build systems, toolchain, CI, flashing
│   ├── Test
│   │   ├── tester             (subagent) test plan and host unit/integration
│   │   └── hil-tester         (subagent) on-target flash, serial, timing
│   └── Hardware
│       └── hardware-engineer  (subagent) schematic, PCB, RTL, and datasheet review, read-only
├── Plan department
│   ├── plan (primary)  head — strategy: read-only, writes nothing
│   ├── Research
│   │   ├── researcher         (subagent) facts with citations, evidence over assertion
│   │   └── financial-researcher (subagent) sourced financial models for securities, portfolios, markets
│   └── Critique
│       └── challenger         (subagent) adversarial pre-build critique of proposals
├── Design department
│   ├── design (primary)  head — design docs & mockups: writes docs/ only
│   ├── Design
│   │   ├── product-designer   (subagent) product & functional design
│   │   ├── architect          (subagent) system design and architecture review
│   │   └── ui-designer        (subagent) visual design specs & mockups
└── AI department
    ├── ai                     (primary)  head — tooling and hiring: discusses, decides, dispatches
    ├── harness-engineer       (subagent) implements agent-tool config and MCP
    └── recruiter              (subagent) writes the hire file
```

`build` heads the build department and is the default agent. It owns execution
and leads the Software, Test, and Hardware teams. `plan` heads the Plan
department: it is read-only, writes nothing, works through strategy with the
user, settles the decision, and hands the design work to `design` when the change
crosses a boundary, and execution to `build`. `design` heads the Design
department: it owns `docs/`, turns the agreed decision into a build-ready design,
and hands the `docs/` set to `build`. The AI department sits apart, headed by its
own primary, and owns both the agent tools and hiring.

The design stage is conditional. Design is required when the change crosses a
boundary something outside it relies on: a wire or network protocol, a public API
or CLI, a file or data format, a pinout or board interface, or a new component. A
bug fix, an internal refactor, or a change confined behind an unchanged boundary
skips the design stage.

The user's own work is embedded systems and Python, with personal stock and
investment analysis also in scope via `financial-researcher`; web apps are
delegated to `web-engineer` end to end, so that agent must verify its own
output.

## Virtual teams (access matrix)

The teams are capability **pools**, not fixed reporting lines. Each primary
draws its own **virtual team** from those pools. This matrix is the source of
truth for who may dispatch whom; the tool configs are derived from it.

Pool membership:

| Pool | Agents |
| --- | --- |
| Research | `researcher`, `financial-researcher` |
| Software | `code-reviewer`, `debugger`, `firmware-engineer`, `firmware-reviewer`, `python-engineer`, `security-reviewer`, `web-engineer`, `toolchain-engineer` |
| Critique | `challenger` |
| AI | `harness-engineer`, `recruiter` |
| Test | `tester`, `hil-tester` |
| Design | `product-designer`, `architect`, `ui-designer` |
| Hardware | `hardware-engineer` |

| Primary | Research | Software | Critique | AI | Test | Hardware | Design |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `build` | full | full | full | harness | full | full | full |
| `plan` | full | analysis | full | none | none | analysis | arch |
| `design` | full | analysis | full | none | none | analysis | full |
| `ai` | full | none | none | full | none | none | none |

Legend:

- **full** — may dispatch any agent in the pool.
- **analysis** — may dispatch only the pool's analysis agents (no source
  writing): Software = `code-reviewer`, `firmware-reviewer`, `security-reviewer`; Design =
  `product-designer`, `architect`, `ui-designer`; Hardware = `hardware-engineer`.
- **arch** — may dispatch only `architect` from that pool. `plan` uses it to
  weigh structure without commissioning the design; the opencode config already
  matches (`architect` is allowed, `product-designer` and `ui-designer` denied).
- **harness** — may dispatch only `harness-engineer` from the AI pool. `build`
  uses it to fix the agent tools from inside a build task; hiring stays with
  `ai`, so `recruiter` remains denied.
- **none** — may not dispatch the pool.

Primaries never dispatch other primaries, and none may dispatch itself. The
built-in `explore` and `general` agents are outside the pools and stay available
to every dispatcher.

How this is enforced per tool:

| Tool | Enforceable? | Mechanism |
| --- | --- | --- |
| opencode | Yes | `permission.task` in `opencode.jsonc`, derived from this matrix |
| Claude Code | Only for a main-thread agent | `tools: Agent(a, b)` — ignored in a subagent definition, so advisory here |
| Codex | No | `[agents]` has no per-target control, so advisory here |

opencode has no team concept of its own; the derived config names agents
individually. A glob such as `*-engineer` cannot respect a pool boundary, so
never use one for this matrix. A department groups teams for ownership; the
pools above still govern dispatch, so a department's teams are not automatically
reachable by that department's head.

## Team roster

Each agent carries a **model profile**, not a named model. No agent pins a model
in any tool: opencode, Claude Code, and Codex all run the session model. The
profile states what the role needs, and the `Model` column below names that
profile. So one org definition works across the three tools. The profiles are:

- `deep` — strongest reasoning, slow is acceptable.
- `fast` — low latency and cheap.
- `vision` — `fast` plus a hard requirement for image input.
- `inherit` — needs nothing specific; follow whatever the session runs.

No profile selects a model by itself. See `Models.md` for which session model
suits each profile.

### Leadership

| Agent | Mode | Model | What it does | Use when |
| --- | --- | --- | --- | --- |
| `build` | primary | `inherit` | The build department head and the default agent. Restates the goal, decomposes it, dispatches each part to the specialist who owns it, collates the results, and verifies. Keeps full tools, so it also does small single-domain work directly. | Anything that needs work done. |
| `plan` | primary | `inherit` | Head of the Plan department. Read-only strategy: consults `explore`, `researcher`, `architect`, `challenger`, `code-reviewer`, `firmware-reviewer`, `security-reviewer`, and `hardware-engineer`, weighs the options, and settles the decision. Writes no files and never implements; it hands the design work to `design` when the change crosses a boundary, and execution to `build`. | The shape of a change should be decided before any code is written. |
| `design` | primary | `inherit` | Head of the Design department. Turns an agreed decision into a build-ready design under `docs/` — product definition, software architecture, flows, front-end and back-end design, UI specs, and the reference mockup. Writes `docs/**` only, never source. Hands the `docs/` set to `build`. | A decision is settled and the change crosses a boundary, so the design must be written before implementation. |

`plan` leads Research and Critique; `design` leads Design; `build` leads
Software, Test, and Hardware. No agent pins a model, so every one of them,
primaries and subagents alike, follows the session model. The teams under them
are listed below.

### Software — build department

| Agent | Mode | Model | What it does | Use when |
| --- | --- | --- | --- | --- |
| `code-reviewer` | subagent | `fast` | Reviews code changes — diffs, staged changes, commits, and local branches — and reports ranked findings with file:line citations. Read-only. | A change needs review before it lands, or a commit or PR needs a sanity check. |
| `debugger` | subagent | `deep` | Reproduces hard bugs, traces the code path, and proves the root cause with evidence. Diagnoses only — it names the failing file and line and the suggested fix, but never edits; the owning engineer applies the change. Also diagnoses timing, power, and memory budget regressions that resist explanation. | A bug resists quick fixes, errors or crashes have no obvious cause, a stack trace needs tracing to source, or a budget regression has no obvious cause. |
| `firmware-engineer` | subagent | `inherit` | Writes bare-metal and RTOS firmware in C, C++, and Rust — drivers, ISRs, DMA, memory-mapped IO, power states, and the bootloader/update path. Follows kernel, Zephyr, or Rust embedded conventions. | Implementing or modifying firmware on microcontrollers, SoCs, and real-time targets. |
| `firmware-reviewer` | subagent | `inherit` | Reviews firmware changes in C, C++, and Rust — undefined behaviour, integer and bounds defects, stack and memory budget, ISR and concurrency safety, DMA and cache ownership, and the project's coding-standard subset — with ranked file:line findings. Replaces `code-reviewer` on firmware diffs; read-only. | A firmware diff needs review before it lands, or a change on a microcontroller, SoC, or RTOS target needs checking against the target's real limits. |
| `python-engineer` | subagent | `inherit` | Writes Python applications, tools, and automation. Follows PEP 8, the project's packaging and test conventions. | Implementing Python code, CLI tools, scripts, or library work. |
| `security-reviewer` | subagent | `inherit` | Reviews code and designs for security — injection, memory safety, secrets, auth, crypto, unsafe deserialization, and supply chain — and reports ranked findings with file:line citations. Also flags dependency licences and provenance; the licence decision stays the human's. Read-only. | A change touches untrusted input, authentication, secrets, network or serial interfaces, anything memory-unsafe, or the dependency supply chain. |
| `web-engineer` | subagent | `inherit` | Builds full-stack web apps autonomously — frontend markup, styles, and TypeScript plus the backend API. Implements `ui-designer` specs. | A web app or web feature must be implemented end to end without a human in the loop. |
| `toolchain-engineer` | subagent | `inherit` | Owns build systems and toolchains — Make, CMake, Zephyr west, cross-compilers, linker scripts, CI, flashing — and the release artifact chain: reproducible build outputs, SBOM/provenance, version bump, changelog, and signed tag on request. Diagnoses build and link failures. | A build breaks, a toolchain must be configured, CI and flashing need work, or a release artifact must be produced. |

### Test — build department

| Agent | Mode | Model | What it does | Use when |
| --- | --- | --- | --- | --- |
| `tester` | subagent | `fast` | Surveys the project, builds the test plan, writes host tests, runs the suite, reports coverage, and runs the configured static analysis when the plan names it as a verifier. | A test plan is needed, host tests must be written or extended, the suite must run and report coverage, or the plan calls for static analysis. |
| `hil-tester` | subagent | `inherit` | Runs tests on real hardware — flashes targets, captures serial output, drives rigs, and measures on-target timing and power against the requirement. Tracks budgets over time and hands an unexplained regression to `debugger`. | Tests must run on the board rather than on the host, or an on-target budget must be tracked. |

### Hardware — build department

Board and silicon review. `hardware-engineer` reads the hardware — schematic,
PCB layout, RTL, datasheet, reference design, errata — and reports trade-offs.
It writes `docs/hardware/` and never implements.

| Agent | Mode | Model | What it does | Use when |
| --- | --- | --- | --- | --- |
| `hardware-engineer` | subagent | `vision` | Reads and reviews schematics, PCB layouts, RTL/Verilog, datasheets, reference designs, and errata, and reports trade-offs. Owns `docs/hardware/`. Analysis only — it never implements. | A board, pinout, power design, RTL block, or part choice must be reviewed before hardware is committed, or hardware documentation under `docs/hardware/` must be written or revised. |

### Design — Design department

`design` owns this team and its output is `docs/`.

| Agent | Mode | Model | What it does | Use when |
| --- | --- | --- | --- | --- |
| `product-designer` | subagent | `fast` | Defines what a product should do and why — user goals, feature scope, functional flows, edge cases, and testable acceptance criteria — as handoff-ready specs for `architect`, `ui-designer`, and the engineers. For a fielded device, also pins the maintenance window, update mechanism, and end-of-life/disposal policy. Domain-agnostic: embedded, Python, and web alike. | Starting a new project or feature, before any technical or visual design. |
| `architect` | subagent | `deep` | Principal software architect. Designs and reviews system architecture, hunts duplicate code, designs event/IPC frameworks, and recommends structure that prevents bugs. Also designs the cross-cutting mechanisms — the update strategy (image layout, rollback, signing-key lifecycle) and fault handling (watchdog policy, crash capture, log discipline). Writes to `docs/architecture/`, `docs/contracts/`, and `docs/reference/`. Rejects overengineering. | Planning a new system or major refactor, reviewing an architecture, deduplicating shared logic, designing an event bus or IPC layer, or designing update and fault-handling strategy. |
| `ui-designer` | subagent | `vision` | Designs tasteful, modern, accessible interfaces and writes handoff-ready design docs plus a reference HTML/CSS mockup under `docs/ui/` for `web-engineer` to implement. Design only — it never edits source. | A web interface needs design tokens, layout, and component specs before implementation. |

### Research — Plan department

Establishes facts before anyone acts on them. Serves every domain, so it sits
under the strategy department rather than under one engineering team. Two
distinct jobs: `researcher` retrieves sourced facts; `financial-researcher`
builds the financial model from sourced data.

| Agent | Mode | Model | What it does | Use when |
| --- | --- | --- | --- | --- |
| `researcher` | subagent | `fast` | Digs original sources (datasheets, errata, vendor SDKs, official docs, upstream history) and the local code, then reports findings with citations. Separates observation from inference from assumption, and says plainly when something is not established. | A decision depends on what is actually true — a part's behavior, an API's version, a library's limits, a protocol's rules. |
| `financial-researcher` | subagent | `inherit` | Financial analysis for stock and investment work — company and sector fundamentals, valuation, macro and rate context, portfolio and position risk, and scenario and sensitivity modelling, with every figure sourced and dated. Read-only analysis, not licensed investment advice. | A security, portfolio, or market decision needs a sourced financial model. |

### Critique — Plan department

Adversarial review. `challenger` attacks a decision, a design, or a spec before
anything is built.

| Agent | Mode | Model | What it does | Use when |
| --- | --- | --- | --- | --- |
| `challenger` | subagent | `inherit` | Attacks a proposal before it is built — a plan, architecture, or spec — to find the wrong assumption, the missing case, the failure mode, and the cost. Read-only and adversarial by design; proposes no design of its own. | Before implementation, when changing course is still cheap, and the proposal must be stress-tested. |

### AI department

The tools we build with, rather than the things we build. `ai` is the primary
you discuss tooling and hiring with; it decides and dispatches `harness-engineer`
to implement tooling changes and `recruiter` to write approved hires. `build`
may also dispatch `harness-engineer` for a tooling fix inside a build task;
only `ai` dispatches `recruiter`.
`toolchain-engineer`, which owns the build toolchain for target code, sits in
the build department's Software team.

| Agent | Mode | Model | What it does | Use when |
| --- | --- | --- | --- | --- |
| `ai` | primary | `inherit` | Head of the AI department. Discusses agent tooling and hiring with the user — what MCP servers, skills, commands, and plugins the tools need, and what new roles the team needs — weighs options, and dispatches `harness-engineer` and `recruiter` to implement. Does not edit config itself. | A tool needs configuring, a skill or command must be written, an MCP server must be set up, or the team must be staffed or expanded. |
| `harness-engineer` | subagent | `fast` | Owns the agent-tool configuration for opencode, Claude Code, and Codex — MCP servers, skills, slash commands, plugins, hooks, permission rules, providers, and model declarations. Validates every change against the opencode config schema. Dispatched by `ai`. | An approved tooling change needs to be implemented and validated. |
| `recruiter` | subagent | `fast` | Writes one or more valid agent files from an approved shortlist. Dispatched by `ai` after approval. | New subagents or primary agents are approved and need files created. |

Built-in agents are not listed here: opencode provides `explore` and `general`;
Codex provides `default`, `worker`, and `explorer`.

## Permissions

Only the opencode definitions carry an explicit permission block. An agent not
listed for a tool inherits the session default.

| Agent | edit | bash | Notable |
| --- | --- | --- | --- |
| `build` | allow | allow | Head of the build department; task access per the Virtual teams matrix |
| `plan` | `*` deny | — | Head of the Plan department; read-only, writes no files; task access per the Virtual teams matrix |
| `design` | `docs/**` allow; `*` deny | — | Head of the Design department; writes design docs and the mockup under `docs/` only, not source |
| `ai` | allow | allow | Task access per the Virtual teams matrix; `question: allow` |
| `recruiter` | allow | allow | Writes agent files |
| `researcher` | docs/**, README.md, AGENTS.md, CLAUDE.md allow; `*` deny | — | Writes research reports only, not source |
| `financial-researcher` | docs/**, README.md, AGENTS.md, CLAUDE.md allow; `*` deny | — | Read-only on source by design; writes financial research reports and models under `docs/research/`, not source |
| `architect` | `WORKFLOW.md`, `WORKLOG.md`, docs/**, README.md, AGENTS.md, CLAUDE.md allow; `*` deny | — | Writes the architecture blueprint and design docs only, not source |
| `challenger` | deny | — | Read-only by design; attacks proposals, never edits |
| `code-reviewer` | deny | — | Read-only by design; hands firmware diffs to `firmware-reviewer` |
| `firmware-reviewer` | deny | — | Read-only by design; replaces `code-reviewer` on firmware diffs |
| `debugger` | deny | allow | Diagnoses only; proves the root cause, never edits |
| `firmware-engineer` | allow | allow | Builds for the real target |
| `python-engineer` | allow | allow | Runs code and tests |
| `security-reviewer` | deny | — | Read-only by design; finds security defects, never edits |
| `web-engineer` | allow | allow | Verifies its own output end to end |
| `toolchain-engineer` | allow | allow | Changes the build and CI; owns the release artifact chain (SBOM, provenance, signed tag on request) |
| `harness-engineer` | allow | allow | Changes tool config, skills, commands, and MCP; dispatched by `ai` |
| `tester` | `docs/testing/**`, `tests/**`, `test/**`, `spec/**`, `__tests__/**` allow; `*` deny | allow | Writes test code in the project's test directories and test documentation under `docs/testing/`; runs the suite and the configured static analysis; never edits production source |
| `hil-tester` | allow | allow | Flashes targets; confirms board and image first |
| `hardware-engineer` | `docs/hardware/**` allow; `*` deny | — | Read-only on source by design; owns `docs/hardware/` and reviews hardware, never implements |
| `product-designer` | docs/**, README.md, AGENTS.md, CLAUDE.md allow; `*` deny | — | Writes product and functional specs, no source |
| `ui-designer` | docs/**, README.md, AGENTS.md, CLAUDE.md allow; `*` deny | — | Writes design docs and the mockup under `docs/` only, not source |

All subagents are limited to fan-out through `explore` and `general`; none may
spawn a copy of themselves.

## Documentation system

The design docs are a `docs/` folder tree written before implementation when the
change crosses a boundary, with `design` owning tree coherence and
`docs/README.md`, the single entry point.

| Folder | Owner |
| --- | --- |
| `requirements/` (required) | `product-designer` |
| `architecture/` (required) | `architect` |
| `contracts/` (required) | `architect` |
| `testing/` (required) | `tester` |
| `operations/` (required) | `toolchain-engineer` |
| `ui/` (optional) | `ui-designer` |
| `research/` (optional) | `researcher`, `financial-researcher` |
| `hardware/` (optional) | `hardware-engineer` |
| `reference/` (optional) | `architect` |
| `security/` (optional) | `architect` writes; `security-reviewer` reviews |

An optional folder is created only when its trigger fires, never scaffolded
empty. Ownership is advisory in Claude Code and Codex, where paths cannot be
enforced in config; in opencode it is enforceable through permission globs.

Two required folders have no specialist design-time writer in the Design
department: `design` drafts `testing/` and `operations/` itself at design time,
and `tester` and `toolchain-engineer` take each over from implementation on.
Design-time text is design-level; the owner refines it after implementation.
`hardware/` is optional, and `hardware-engineer` owns it at design time and
after.

The folder tree and the full workflow are defined in the `project-design` skill.

## How a hire changes the org

1. `ai` interviews the user and proposes a shortlist.
2. The user approves in one click.
3. `recruiter` writes `opencode/agents/<name>.md` and the matching mirrored
   `claude/agents/<name>.md` and `codex/agents/<name>.toml`. `setup.sh sync`
   copies a body, it never creates a mirror file.
4. `ai` adds a row to the owning `AGENTS.md` dispatch table and runs
   `bash setup.sh sync apply <name> --tool both` to keep the mirrors true.
5. The user adds the row here, to keep this roster current.
6. When the hire joins a pool, update the access matrix here,
   `opencode/opencode.jsonc`'s `permission.task` blocks, and the inline
   `permission.task` deny list in `opencode/agents/ai.md` together — all three
   in the same pass, or the grant and its enforcement drift apart.
7. Restart the affected tool — config loads once at startup.

This roster is the user's document. It is not installed into any tool and no
agent reads it at runtime; the dispatch tables are what agents read.

The full pipeline and the valid agent frontmatter are defined in the
`staffing` skill.

## Cross-tool sync

| Tool | Repo source | Installed to |
| --- | --- | --- |
| opencode | `opencode/agents`, `opencode/commands`, `opencode/AGENTS.md`, `opencode/opencode.jsonc` + `hosts/<host>.jsonc` | `~/.config/opencode/...` |
| Claude Code | `claude/agents`, `claude/commands`, `claude/CLAUDE.md`, `claude/settings.json` + `hosts/<host>.jsonc` | `~/.claude/...` |
| Codex | `codex/agents`, `codex/skills`, `codex/AGENTS.md`, `codex/config.toml` + `hosts/<host>.jsonc` | `~/.codex/agents`, `~/.agents/skills`, `~/.codex/AGENTS.md`, `~/.codex/config.toml` |
| all three | `skills/<group>/` (shared skills, linked flat into each tool) | each tool's skill directory |

Run `bash setup.sh link --host <host>` from this repo to sync all three, or
`bash setup.sh link <tool> --host <host>` for one. Agent files are symlinked;
the three config files are rendered from the general part plus the host profile.
See `CLAUDE.md` for details.
