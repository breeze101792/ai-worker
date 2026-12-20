# MOD-0004 — `scripts/setup-ui.sh` (interactive front end)

**Purpose:** choose the host, tools, groups, and mode interactively, show the
exact command, run it, and report what the exit code means (IF-0001, F5).

**Must not do:** compose or install a config, link anything, pull anything, or
re-implement a rule of `setup.sh` or `render-configs.py`. It builds an argv and
runs it. It parses no host profile. It reads no model ID.

**Dependencies:** bash 3.2 builtins only — `printf`, `read`, `shopt`, arrays,
`case`. No external command (`tput`, `clear`, `stty`, `tail`, `sed`, `realpath`
are all absent from the closed PATH and from this script). Calls
`bash <repo>/setup.sh list-groups` to read the group table; it calls nothing
else in the repo.

**State owned:** the mode table, the tool-name constant, the current selection
(mode, host, tools, groups, dry run), the screen cursor.

**Visibility:** public — invoked only as `setup.sh ui` (IF-0001).

## Location and invocation

    bash <repo>/scripts/setup-ui.sh [--host SPEC] [--group SPEC] [--dry-run] [--print-plan]

`setup.sh cmd_ui` forwards only the flags the user gave it: `--host` (the raw
spec), `--group` (the raw spec), `--dry-run` when set, `--print-plan` when set.
Raw specs are forwarded unvalidated; this module is the only validator. Repo
root is resolved from `${BASH_SOURCE[0]}` with `cd` + `pwd` (no `realpath`).

## Mode table

The single place an argv shape is written. Order is the cycle order on Screen 1.

| Mode | Words after `setup.sh` | Host | `--group` | `--dry-run` |
| --- | --- | --- | --- | --- |
| `setup` | `link <tools>` | yes | yes | yes |
| `render` | `render` | yes | no | yes |
| `pull` | `pull` | yes, not `none` | no | yes |
| `full` | `all <tools>` | yes, not `none` | yes | yes |
| `check` | `render --check` | yes | no | no |

Rules that fix the wording:

1. `<tools>` is the checked tools joined with `,` in `UI_TOOLS` order.
2. `--host` is **always** emitted: `--host <name>` or `--host none`. Omitting it
   would let `HOST_PROFILE` decide (`setup.sh:957-960`) and could trip the
   downgrade guard (`render-configs.py:1058`). The review screen must show what
   runs.
3. `--group` is emitted only when the checked groups are a strict subset of the
   group table, joined with `,` in `list-groups` order. All groups checked means
   omit it — `all` and the omission are the same thing, and `--group all,core`
   is an error (`setup.sh:897-900`). No screen can compose that spec.
4. `--dry-run` is emitted for `setup`, `render`, `pull`, `full` when the toggle
   is on. Never for `check` (check wins, `setup.sh:397-399`).
5. Every word is validated at build time: a tool or group word may carry `,` as
   its separator, and every comma-separated part, plus every other word, must
   match `^[A-Za-z0-9._-]+$`; a word that fails exits 2 with `Invalid plan word:
   <word>`. The repo root and `setup.sh` path must match `^[A-Za-z0-9._/-]+$`
   (validated before argument parsing); otherwise `--print-plan` cannot be split
   on whitespace and the script exits 2 with `Repository path is not supported`.
   Together these are what let the printed plan be split on whitespace.

## Discovery

| Table | Source | Order |
| --- | --- | --- |
| modes | the mode table above | fixed |
| hosts | `hosts/*.jsonc` under the repo root, stem only, plus `none` first | `LC_ALL=C` glob |
| tools | `UI_TOOLS=(opencode claude codex)` | fixed |
| groups | `bash setup.sh list-groups`, first field of every row except the `all` row | printed order |
| detected tools | `command -v <tool>` (a bash builtin) or `<home>/.config/opencode`, `<home>/.claude`, `<home>/.codex` present | tool order |

Tool names are restated here because `resolve_tool` is a `case` and cannot be
enumerated in bash 3.2. The suite asserts the set equals the `Available:` list
in `setup.sh help` (T-0167), so a fourth tool cannot be added silently.

If `list-groups` fails or prints no group rows, exit 2 with its stderr. A row
whose first field is empty or outside `[A-Za-z0-9._-]` is not a group name: exit
2 with `Unexpected list-groups row: <row>`.

## Seeding and validation

Seeds, in priority order: the forwarded flag, then `HOST_PROFILE` / `SKILL_GROUP`
as `setup.sh` reads them, then the default — host `none`, the detected tools
(all tools when none was detected), the `core` group alone (the first group when
the table has no `core`), dry run off. Mode always starts at `setup`. Detection
never writes anything: it only pre-checks boxes.

| Input | Rule | On failure |
| --- | --- | --- |
| `--host` spec | a discovered host name or `none`; an empty spec is not a seed | stderr `Unknown host: <spec>` or `Empty --host value`, exit 1 |
| `--group` spec | `all`, or comma-separated discovered group names, no empty part; an empty spec is not a seed | stderr `Unknown skill group: <part>` or `Empty --group value`, exit 1 |
| tools | never empty | — (toggle refuses clearing the last box) |
| mode with a host required (`pull`, `full`) | not selectable while host is `none` | — (cycle skips them) |

## `--print-plan`

Non-interactive, read-only, needs no TTY. Prints the command line for every
selectable mode, one per line, in mode order, each as
`bash <repo>/setup.sh <words>`; modes unavailable for the seed are omitted.
Seeds apply exactly as in the picker, so `SKILL_GROUP=web` dumps `--group web`,
`--host nixlab` dumps `--host nixlab`, and an unseeded plan carries
`--group core` and only the detected tools. Exit 0. Exit 1 on a bad seed, exit 2
on a failed discovery or an invalid word. The suite takes each line, splits it
on whitespace, and **runs it in the sandbox** — the dump is only useful if it is
the same list the run screen executes. There is one `build_plan` function; both
paths call it.

## Screens and terminal handling

Specified in `docs/ui/screens.md`. A full-terminal double-line frame (width =
`COLUMNS`, height = `LINES`, bottom border last, no trailing newline), 16-colour SGR,
`NO_COLOR` respected, ASCII glyph fallback when the locale names UTF-8 but bash
is not in multibyte mode, and refusals below 40 columns or 8 rows. Size is asked for with a cursor-position
report (`\e[999;999H\e[6n`), because `COLUMNS`/`LINES` are not exported by a
terminal; the environment and then `80x24` are fallbacks, and any bytes typed
during the probe are replayed as the first key. In code:

- The frame is rendered into an array of exactly `LINES` strings of `COLUMNS`
  cells and painted from it: `ui_paint_all` clears and writes every row,
  `ui_flush` writes only the rows that differ. Full paint at entry, on a mode
  change, on the review screen, and after a resize; two rows on a cursor move.
- Resize: a `WINCH` trap sets a flag only. The loop re-queries the size, rebuilds
  the layout, and repaints; because bash does not interrupt a blocked `read` on
  `SIGWINCH`, the key read is `read -t 1` and the timeout is what notices an
  idle resize. A shrink below the minimum takes the entry refusal path.
- Terminal restore is a single `ui_leave` function: `\e[?25h\e[?1049l`. It is
  the trap body for `INT`, `TERM`, and `EXIT`, and the last call on quit; `q`,
  `Esc`, an error, a signal, and the run screen all go through it. The script
  never changes terminal modes (no `stty`, no raw mode); `read -s` handles
  no-echo and `read -n` the single-character read, so there is no terminal
  state left to strand.
- The child is the foreground process of the screen it inherits: the UI calls
  `ui_leave`, prints the command line, runs it with no redirection and no
  backgrounding, waits, prints the result from the table in `screens.md`, then
  re-enters. `UI_RUNNING=1` is set while it runs; the `INT` and `TERM` traps
  return without acting in that state so the wait finishes and the child's own
  status is reported. `Ctrl-C` therefore stops the child, not the UI, and only the child
  is in the terminal process group.
- Keys are decoded one byte at a time. `read -t 0` to test for a pending byte
  is not relied on; `-t 1` is used after `ESC` because bash 3.2 rejects
  fractional timeouts. `q` is the instant quit.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | quit from a menu screen; `--print-plan` printed the plan |
| 1 | bad or empty seed, not a TTY, `TERM=dumb`, fewer than 40 columns, or fewer than 8 rows |
| 2 | discovery or IO failure (`list-groups` failed or printed an unexpected row, the UI helper is missing), an invalid argv word, or an unsupported repo path |
| 130 | `Ctrl-C` at a menu screen (child never started) |
| 143 | `SIGTERM` at a menu screen (child never started) |

The result of a run inside the UI never changes the UI's exit code; it is
displayed and returned to on screen. `setup.sh ui` exits with this code.

## REFUSAL: not a terminal

With no `--print-plan` and either `-t 0` or `-t 1` false, or `TERM=dumb`, the
script writes nothing to the terminal, prints to stderr
`ui needs a terminal (or use --print-plan)` and exits 1.

## VERIFICATION

| Clause | Proof | Test |
| --- | --- | --- |
| mode table argv shapes | dumped plan run in the sandbox | T-0161 |
| `--host none` is literal | dumped plan carries `--host none` | T-0162 |
| invalid word and failed discovery exit 2 | sandbox case | T-0170 |
| bare `setup.sh`: UI on a terminal, `all` otherwise | pty case | T-0180, T-0181 |
| detected tools seed the boxes | sandbox case | T-0182, T-0184 |
| `core` alone is the default group | dumped plan | T-0183 |
| frame fills the terminal: width `COLUMNS`, height `LINES` | pty case | T-0181 |
| fewer than 40 columns, or fewer than 8 rows, refuses | pty cases | T-0186, T-0187 |
| no tool detected → every tool checked | sandbox case | T-0185 |
| a cursor move rewrites two rows, no clear | pty case | T-0188 |
| a resize repaints at the new size | pty case | T-0189 |
| shrinking below the minimum refuses | pty case | T-0190 |
| group word in `list-groups` order, all-groups omission | sandbox case | T-0171, T-0172 |
| subset groups compose `--group`, executed | sandbox link effect | T-0163 |
| bad seed rejected | exit 1 | T-0164 |
| `--dry-run` on every plan; executed writes nothing | `assert_unchanged` | T-0166 |
| tool set equals `setup.sh help` | host case | T-0167 |
| non-TTY refuses | exit 1, no writes | T-0160 |
| bash 3.2 construct clean | MOD-0003 extended | T-0168 |
| keys, resize, Ctrl-C, terminal restore | by hand on a real terminal | — (accepted cost) |
