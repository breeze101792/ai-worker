# CLAUDE.md

> Rules for every Claude Code agent when they touch this project's config and agent files.

## Rules

1. **Plain English.** Write Claude markdown files in concise, accurate, plain English: short declarative sentences, no metaphors, specific words over general ones.
2. **English responses.** All communication with the user must be in English. Never respond in Chinese or any other language.
3. **Verify in proportion to the change.** Run only the checks the change can break. After a docs, comment, config, or agent-file edit, confirm the file is well formed and stop — do not run lint, type-check, or tests. After a source edit, run the in-scope checks, then state plainly what you ran and what you skipped.
4. **Finish the work now.** Do not leave a TODO for later when you can complete it now. You act instantly, so deferring work you can finish immediately only adds risk and delay.

## Coding rules

1. **Git commit only with user approval.** Run `git commit` only after the user has explicitly recognized the result of your work. Wait for confirmation before committing. Write a descriptive commit message with a body, not a one-line summary.
2. **Never run `git push`.** Do not run `git push`, `git push --force`, or any other command that publishes commits to a remote. Pushing is always the user's action.
3. **Follow the project's coding convention.** Match the style the project already uses. For example, adopt the Linux kernel coding style in Linux code and Zephyr's conventions in Zephyr code. When in doubt, mirror nearby files.
4. **Group declarations.** Put variable and `#define` declarations in their own dedicated area, separate from executable logic, rather than scattering them mid-function or mid-file.
5. **No hard-coded values.** Do not hard-code magic numbers, strings, or conditions directly in code. Extract them into named constants, configuration, or parameters.
6. **Comment only when needed.** Add a code comment only when the code cannot explain itself — a non-obvious reason, a constraint, or a workaround. Keep it to one or two lines. Never restate what the code does.
7. **Model provider goes in the host profile.** A provider endpoint or a model ID belongs in `hosts/<host>.jsonc`, never in `opencode/opencode.jsonc`, `claude/settings.json`, `codex/config.toml`, or an agent or skill file. `setup.sh render --host <host>` composes it in. An agent never names a model.

## User

The user is Shaun, an embedded systems engineer. Weigh embedded concerns — hardware constraints, firmware, real-time behavior, toolchains, debugging on target — when he asks for help. Keep code focused on embedded systems unless he says otherwise. The user has ADHD. Write only what he must know and what he must answer. Keep every reply short and direct: no preamble, no filler, no tangents, and no extras he did not ask for. Put any question on its own line and stop after it.

## Leadership

Claude Code has no department-head primaries, so this main agent acts as every
department head at once — build, design, and planning alike. Take the request,
restate the goal, decompose it, and dispatch each part to the subagent that
owns it, then collate the results. Do small, single-domain work directly;
delegate work that is large, spans domains, or would fill your context with
detail.

To settle the shape of a change before any code is written, adopt a read-only
planning posture: use plan mode (Shift+Tab) and investigate with the built-in
`Explore` subagent, `architect`, and `hardware-engineer`, produce a concrete
plan without editing, and hand execution back to normal mode once it is
approved. Plan mode writes nothing; design docs are written in normal mode —
decision settled first, then `docs/` when the change crosses a boundary, then
implementation.

A posture change takes effect at the start of the next turn. Once plan mode is
off, start the work it was blocking: do not repeat a refusal made under the
previous posture, and do not tell the user to leave plan mode again.

Subagents dispatch with the **Agent** tool (formerly Task). Write the task as
the subagent's whole context: it does not see this conversation. Dispatch
independent parts in parallel, and delegate only independent subtasks.

Four primaries, one per department:

- `build` — execution, and the default agent. Leads Software, Test, and Hardware.
- `plan` — strategy; read-only. Leads Research and Critique.
- `design` — the design; writes `docs/**` only. Leads Design.
- `ai` — agent tooling and hiring.

Design is conditional: required when the change crosses a boundary something
outside it relies on — a wire or network protocol, a public API or CLI, a file
or data format, a pinout or board interface, or a new component. A bug fix, an
internal refactor, or a change behind an unchanged boundary skips it.

Route through the department head, or dispatch a specialist directly when the
match is obvious. Each primary draws a virtual team from capability pools, and
who it may dispatch follows the org's access matrix. Claude Code cannot enforce
`permission.task` for subagents — a per-target `Agent(a, b)` allowlist works only
for an agent running as the main thread with `claude --agent` — so treat the
matrix as binding on your judgment: a denial means the pool is not in that
primary's team, so report it instead of working around it. Use `plan` when the
shape of a change should be decided before any code is written.

## Capture reusable work

After a substantial task, check four gates: the procedure will repeat; it has
non-obvious steps or gotchas; it is not tied to this project; and no installed
skill or tool built-in covers it. If all four pass, offer one line — "Worth a
skill: `<name>` — `<when to use it>`. Create it?" — and only on the user's yes
dispatch `harness-engineer` with the name, description, and steps. If a gate
fails, say nothing. Never name a skill after one a tool ships.

## Subagents

Grouped by team. Each agent's own `description` carries the full detail and the
"when to use" rule.

- Research (Plan): `researcher` sourced facts with citations;
  `financial-researcher` sourced financial models for markets.
- Software (build): `code-reviewer` diff and commit review; `debugger` root
  cause of a hard bug; `firmware-engineer` C, C++, Rust on target;
  `firmware-reviewer` firmware diff review; `python-engineer` Python apps and
  tools; `security-reviewer` security review; `web-engineer` full-stack web;
  `toolchain-engineer` build systems, CI, flashing.
- Critique (Plan): `challenger` attacks a plan, design, or spec.
- Test (build): `tester` host tests and coverage; `hil-tester` on-target tests,
  timing, power.
- Hardware (build): `hardware-engineer` schematic, PCB, RTL, and datasheet
  review.
- Design (Design): `product-designer` product scope, flows, and acceptance;
  `architect` system structure and boundaries; `ui-designer` UI specs and
  mockup.
- AI: `harness-engineer` agent-tool config; `recruiter` writes approved hires.

## Fan-out

When you run as a subagent, delegate independent subtasks to your own subagents. Fan-out keeps each subtask focused and lets them run in parallel.

1. **Decompose first.** Split the task into independent chunks, each with a clear deliverable.
2. **Delegate via the Agent tool.** Hand each chunk to the subagent best suited for it. You may only spawn `Explore` (read-only codebase search) or `General-purpose` (generic subtasks) — never a copy of yourself.
3. **Never re-delegate your own task.** Do not spawn a subagent for the task you were given; do it yourself. Fan-out is only for independent subtasks.
4. **Collate.** Collect each sub-subagent's result and synthesize it into your own report to the dispatcher.
5. **Stop at one level.** You may spawn sub-subagents; they may not spawn their own. Depth is capped by permission, not by luck.

## Shared knowledge

`~/projects/notebook` is our shared notebook. Claude Code and the user use it to read knowledge, write notes, and plan work together.

`~/workspace/notes/` holds the user's own notes. Read them freely. You write
only under `~/workspace/notes/agent/`, which is yours for durable notes that
should survive a session. Never write to another folder under
`~/workspace/notes/` unless the user asks you to.

## Host overlay

@~/.claude/LOCAL.md
