# ADR-0006 — pure-bash ANSI TUI for `setup.sh ui`

**Status:** accepted

## Context

The user asked for an interactive setup screen, entered with a new
`setup.sh ui`, pointing at `/mnt/projects/tools/shellscripts/tools/cli/cli.sh`
as the reference: a bash script that reads single keys with `read -s -n 1`,
addresses the cursor with ANSI escapes, and marks the current row in reverse
video. The first draft used stdlib Python `curses` and a worker thread to stream
the child's output into a pane; `challenger` found that it needed explicit
process-group, SIGINT, terminal-restore, and decode-error ownership on the
destructive path, and that the sandbox suite cannot drive it.

Two hard constraints meet: `setup.sh` runs on macOS bash 3.2 (`README.md:183`),
and the test sandbox closes `PATH` to ten commands (`tests/harness.py:35`), none
of which is `tput`, `clear`, `stty`, or `tail`.

## Decision

Write the front end as `scripts/setup-ui.sh` in bash 3.2, as a direct child of
`setup.sh ui`, and use the reference's interaction model without its bash-4
constructs.

1. **No curses, no Python, no new dependency.** Rendering is `printf` of ANSI
   escapes. Input is `read -s -n 1` (which does not require changing terminal
   modes, so nothing can be left stranded). The script calls no external
   command at all; the only subprocesses are `bash setup.sh list-groups` and the
   run itself.
2. **No output pane; the child owns the terminal.** The UI leaves the alternate
   screen, runs the composed command in the foreground, and re-enters when it
   exits. Real output streams in real time with no buffering, decoding, or
   partial-line state. `Ctrl-C` reaches only the child; the UI reads the child's
   exit status and prints the meaning in a per-mode table. This removes the
   whole class of findings about signal forwarding and terminal restore.
3. **Adapt to bash 3.2 where the reference is not.** `read -t 0.005` is bash 4
   and is rejected on macOS; a bare `ESC` is disambiguated with `-t 1` instead,
   accepting up to one second on `Esc` and naming `q` as the instant quit.
   `realpath` is replaced by `cd` + `pwd`; the reference's `${var,,}` and
   `nproc` are not used.
4. **Framed and coloured, with an ASCII fallback.** The screen fills the
   terminal with a double-line frame (width `COLUMNS`, height `LINES`) with a
   title bar, section rules, and a hint bar; 16-colour
   SGR marks the cursor row, checked boxes, warnings, and errors. Glyphs are
   chosen once at entry: UTF-8 box-drawing when the locale names UTF-8, ASCII
   otherwise. `NO_COLOR` removes colour only. Below 40 columns or 8 rows the UI
   refuses rather than painting a frame it cannot fit.
5. **Full redraw, not cell painting.** `\e[H\e[J` then every line per key. The
   reference positions each cell; here the screen is small enough that a fresh
   paint is simpler and cannot leave stale characters on resize or a hidden row.
6. **One argv builder, two callers.** The run screen and `--print-plan` call the
   same function; the suite executes the dumped lines in the sandbox, so the
   plan cannot drift from the run without a red test.

## Consequences

- The interactive path cannot be driven by the current suite (no pty, `TERM=dumb`;
  `tests/harness.py:383-386`). Discovery, seeding, argv shape, refusal, and the
  executed plan are covered by tests; key handling, resize, `Ctrl-C`, and
  terminal restore are verified by hand. Accepted for a three-screen menu.
- bash 3.2 is enforced statically, not run; the MOD-0003 check is extended to
  `scripts/setup-ui.sh`.
- Multi-byte glyphs are written as literals and assumed one cell wide, which
  holds for the box-drawing and arrow ranges used here.
- Tool names are restated in the UI (bash cannot enumerate a `case`); the suite
  cross-checks them against `setup.sh help`.
- The alternate screen (`\e[?1049h`) is assumed; every target terminal on macOS
  and Linux supports it. Without it the script still works, leaving the last
  screen in scrollback.

## Alternatives rejected

- **Python `curses` + streaming pane** — needs process-group and decode-error
  ownership on the write path for no gain; cannot be tested better in the
  current sandbox.
- **`whiptail`/`dialog`** — external dependency not shipped on macOS.
- **`list-tools` verb on `setup.sh`** — bash 3.2 cannot enumerate `resolve_tool`,
  so it would restate the names a fourth time, and it adds public CLI surface
  for one caller.
