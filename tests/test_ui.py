"""Cases J and K — the `ui` front end (T-0160…T-0172, T-0180…T-0186).

The interactive screens need a pty and are otherwise not driven here
(ADR-0006). These cases cover the contract of `setup.sh ui`: the refusal
without a terminal, the `--print-plan` dump, the seeds, the tool detection, the
default group, and the bare-`setup.sh` dispatch (T-0181 is the one case that
drives a real pty). A dumped line is only accepted when it is a command that
actually runs, so every line a case depends on is executed in the sandbox
through the harness (MOD-0004, `docs/testing/cases.md` sections J and K).
"""

from __future__ import annotations

import fcntl
import os
import pty
import re
import select
import signal
import struct
import subprocess
import termios
import time
from typing import Iterable, Mapping, Sequence

from tests import compat, fixtures, harness

MODES = ("setup", "render", "pull", "full", "check")
MODE_HEADS = {"link": "setup", "render": "render", "pull": "pull", "all": "full"}
CHECK = "check"
PLAN_PREFIX = "bash"
PLAN_SCRIPT = "setup.sh"
SETUP_PATH = f"repo/{PLAN_SCRIPT}"
SETUP_REAL_PATH = "repo/setup-real.sh"
# MOD-0004 rule 5: a plan word is validated to this charset at build time.
PLAN_WORD = re.compile(r"^[A-Za-z0-9._-]+$")
HOST_FLAG = "--host"
GROUP_FLAG = "--group"
CHECK_FLAG = "--check"
DRY_RUN_FLAG = "--dry-run"
LIST_GROUPS = "list-groups"
NONE_HOST = "none"
HOST = "nixlab"
OTHER_HOST = "ollama"
CORE_GROUP = "core"
WEB_GROUP = "web"
NAS_GROUP = "nas"
GROUP_ALL = "all"
NO_TTY_MESSAGE = "ui needs a terminal"
INVALID_WORD_MESSAGE = "Invalid plan word"
DISCOVERY_MESSAGE = "list-groups failed"
PROVIDER_KEY = "provider"
DRIFT_LINE = "// drift probe written by the case\n"
AVAILABLE = re.compile(r"Available:\s*(.+)")
TERMS = ("dumb", "xterm")
CORE_SKILLS = ("project-design", "review-feature", "staffing")
CORE_COMMANDS = (
    "design.md",
    "docs.md",
    "hire.md",
    "implement.md",
    "review.md",
    "testarch.md",
)
WEB_SKILL = "webapp-design"
NAS_SKILL = "private-search"
WEB_COMMAND = "webapp.md"
# A host stem the plan charset rejects, and the profile file it needs (T-0170).
SPACED_HOST = "a b"
SPACED_PROFILE = f"repo/hosts/{SPACED_HOST}.jsonc"
# T-0170 half two: a `setup.sh` whose `list-groups` cannot be read. The real
# script is copied beside it, so a forwarded command still works.
DISCOVERY_SHIM = """here="."
case "$0" in
  */*) here="${0%/*}" ;;
esac
if [[ "${1:-}" == "list-groups" ]]; then
  printf '%s\\n' "list-groups probe failed" >&2
  exit 3
fi
exec bash "$here/setup-real.sh" "$@"
"""
DISCOVERY_STDERR = "list-groups probe failed"
# Per tool, one linked entry and one installed target: the effect of `link`.
TOOL_EFFECTS = {
    "opencode": (fixtures.OPENCODE_AGENTSMD, fixtures.OPENCODE_TARGET),
    "claude": (fixtures.CLAUDE_AGENTSMD, fixtures.CLAUDE_TARGET),
    "codex": (fixtures.CODEX_AGENTSMD, fixtures.CODEX_TARGET),
}
# The exit `render --check` gives on a tree nothing was installed into: drift.
CHECK_ON_A_FRESH_TREE = 1
# REQ-UI-011: a tool is detected by its config directory or by `command -v`.
PROBE_FILE = ".keep"
DETECT_DIRS = {
    "opencode": fixtures.OPENCODE_DIR,
    "claude": fixtures.CLAUDE_DIR,
    "codex": fixtures.CODEX_DIR,
}
# One real-terminal case (T-0181) drives its own child; the keys and the frame
# come from `docs/ui/screens.md`.
PTY_PROGRAMS = {"setup": ("bash", "setup.sh")}
PTY_KEYS = b"q"
PTY_COLUMNS = 100
PTY_LINES = 40
PTY_CHUNK = 1 << 16
PTY_POLL = 0.2
PTY_RETRY = 1.0
PTY_QUIET = 0.3
PTY_QUERY_GRACE = 1.2
PTY_TIMEOUT = 30.0
PTY_WINDOW = (PTY_COLUMNS, PTY_LINES)
# `scripts/setup-ui.sh` asks the terminal for its size with a cursor-position
# report; a bare pty answers nothing, so the helper replies like a terminal.
SIZE_QUERY = b"\x1b[6n"
# A step is a key group, a (columns, lines) pair that resizes and signals, or
# a float that leaves the picker idle for that many seconds.
PtyStep = bytes | tuple[int, int] | float
PTY_STEPS: tuple[PtyStep, ...] = (PTY_KEYS,)
PTY_STEPS_TIMEOUT = 10.0
# Longer than one idle tick of the key read, so a tick that quits is caught.
IDLE_WAIT = 2.5
TERM_XTERM = "xterm"
UTF8_LOCALE = "C.UTF-8"
ASCII_LOCALE = "C"
FRAME_UTF8 = "╔"
ASCII_FRAME_RULE = "+=="
LINKED_MESSAGE = "[INFO]  Linked"
# T-0186: below the 40-column minimum the UI refuses instead of drawing.
NARROW_COLUMNS = 20
NARROW_MESSAGE = "ui needs at least 40 columns (have 20)"
# T-0187: below the 8-row minimum it refuses too.
NARROW_ROWS = 7
ROWS_MESSAGE = "ui needs at least 8 rows (have 7)"
# The frame is full screen, so its corners are the glyph table per locale:
# (top-left, top-right, bottom-left, bottom-right, every left/right edge glyph).
BORDERS = {
    UTF8_LOCALE: ("╔", "╗", "╚", "╝", "║╔╠╚╗╣╝"),
    ASCII_LOCALE: ("+", "+", "+", "+", "|+"),
}
# A full repaint, and the keys the incremental painter answers.
REDRAW = "\x1b[H\x1b[J"
SCREEN_ESCAPE = re.compile(r"\x1b\[([0-9;?]*)([A-Za-z])")
CURSOR_MOVE = re.compile(r"\x1b\[([0-9]+);1H")
CURSOR_MARKER = "▸"
# T-0188 and T-0189 start below the frame size and change it.
START_WINDOW = (80, 24)
SHRUNK_WINDOW = (30, 10)
SHRUNK_MESSAGE = "ui needs at least 40 columns (have 30)"
# The MOD-0004 constructs the UI must not use, with one fixture each (T-0168).
UI_RULE_FIXTURES = (
    ("fractional read -t", "read -s -n 1 -r -t 0.5 key\n"),
    ("realpath", "root=$(realpath ./scripts)\n"),
)
# Remembered selection (MOD-0004, IF-0006): the state file, and the keys that
# drive a run from Screen 1 — cycle to the mode, move down to Run, Enter opens
# the review, Enter runs, any key returns, and `q` quits.
STATE_FILE = "repo/.ui-state"
KEY_ENTER = b"\r"
KEY_DOWN = b"j"
KEY_RIGHT = b"l"
KEY_RETURN = b"x"
KEY_QUIT = b"q"
# T-0228: the keys from the Command row to check every group box and open Run:
# down to `web` (row 7), space, down to `nas`, space, down to Run, Enter.
CHECK_ALL_GROUPS_KEYS = (
    KEY_DOWN * 7 + b" " + KEY_DOWN + b" " + KEY_DOWN + KEY_ENTER
)
# T-0228: the declarations and command-list arm a new group needs in the
# sandbox copy of setup.sh.
GROUP_NAMES_LINE = "SKILL_GROUP_NAMES=(core web nas)"
GROUP_NAMES_WITH_EXTRA = "SKILL_GROUP_NAMES=(core web nas extra)"
GROUP_COMMANDS_ANCHOR = (
    '    nas)  printf \'%s\' "" ;;\n'
    "    *)    return 1 ;;\n"
)
GROUP_COMMANDS_WITH_EXTRA = (
    '    nas)  printf \'%s\' "" ;;\n'
    '    extra) printf \'%s\' "" ;;\n'
    "    *)    return 1 ;;\n"
)


def children(sandbox: harness.Sandbox, relpath: str) -> list[str]:
    """The direct children of one sandbox directory, from the snapshot."""
    prefix = relpath.rstrip("/") + "/"
    names = {
        key[len(prefix) :].split("/")[0]
        for key in sandbox.snapshot()
        if key.startswith(prefix)
    }
    return sorted(names)


def available_tools(help_text: str) -> set[str]:
    """The tool names after `Available:` in `setup.sh help`, as a set."""
    match = AVAILABLE.search(help_text)
    if match is None:
        return set()
    return {
        name.strip() for name in re.split(r"[,\s]+", match.group(1)) if name.strip()
    }


class UiCases(harness.SandboxTestCase):
    """Cases T-0160…T-0172, plus the plan helpers every one of them uses."""

    # -- plan helpers ---------------------------------------------------

    def print_plan(
        self,
        sandbox: harness.Sandbox,
        *args: str,
        env: Mapping[str, str | None] | None = None,
    ) -> list[list[str]]:
        """Run `setup ui --print-plan` and return each line split into words."""
        result = sandbox.run(["setup", "ui", "--print-plan", *args], env=env)
        self.assertExit(result, 0)
        lines = [line for line in result.stdout.splitlines() if line.strip()]
        self.assertTrue(lines, result.describe())
        return [self.split_plan_line(sandbox, line, result) for line in lines]

    def split_plan_line(
        self, sandbox: harness.Sandbox, line: str, result: harness.RunResult
    ) -> list[str]:
        """Split one printed line, check it points into the sandbox, drop its head.

        The line is `bash <repo>/setup.sh <words>`; the words are what a run
        screen executes. The repo in it must be this sandbox's copy, never the
        real working tree.
        """
        words = line.split()
        self.assertGreaterEqual(len(words), 2, line)
        self.assertEqual(words[0], PLAN_PREFIX, line)
        expected = os.path.realpath(sandbox.path(SETUP_PATH))
        self.assertEqual(os.path.realpath(words[1]), expected, line)
        return words[2:]

    def run_plan_line(
        self,
        sandbox: harness.Sandbox,
        words: list[str],
        *,
        env: Mapping[str, str | None] | None = None,
    ) -> harness.RunResult:
        """Run one split plan line as the run screen does: `setup.sh <words>`."""
        return sandbox.run(["setup", *words], env=env)

    def mode_of(self, words: list[str]) -> str:
        """The mode a plan line belongs to, from its first word."""
        if not words or words[0] not in MODE_HEADS:
            self.fail(f"plan line does not start with a mode's command: {words}")
        mode = MODE_HEADS[words[0]]
        if mode == "render" and CHECK_FLAG in words:
            return CHECK
        return mode

    def mode_words(self, plan: list[list[str]], mode: str) -> list[str]:
        """The one plan line for `mode`."""
        matching = [words for words in plan if self.mode_of(words) == mode]
        self.assertEqual(len(matching), 1, f"{mode} lines in {plan}")
        return matching[0]

    def tools_of(self, words: list[str]) -> list[str]:
        """The comma-separated tool list a `link`/`all` plan line carries."""
        self.assertIn(words[0], ("link", "all"), words)
        self.assertGreaterEqual(len(words), 2, words)
        return words[1].split(",")

    def flag_value(self, words: list[str], flag: str) -> str | None:
        """The single word after `flag` on a plan line, or None when absent."""
        if flag not in words:
            return None
        index = words.index(flag) + 1
        self.assertLess(index, len(words), f"{flag} has no value in {words}")
        return words[index]

    def group_names(self, sandbox: harness.Sandbox) -> list[str]:
        """The checkbox groups, in the order `list-groups` prints them."""
        result = sandbox.run(["setup", LIST_GROUPS])
        self.assertExit(result, 0)
        names = [
            line.split()[0]
            for line in result.stdout.splitlines()
            if line.split() and line.split()[0] != GROUP_ALL
        ]
        self.assertEqual(len(names), len(set(names)), result.describe())
        self.assertTrue(names, result.describe())
        return names

    def detect_tools(self, sandbox: harness.Sandbox, tools: Iterable[str]) -> None:
        """Create each tool's config directory, so the probe detects only those."""
        for tool in tools:
            self.assertIn(tool, DETECT_DIRS, f"no config directory for {tool!r}")
            sandbox.write_text(f"{DETECT_DIRS[tool]}/{PROBE_FILE}", "")

    # -- executing a plan line ------------------------------------------

    def assert_plan_effect(
        self, mode: str, words: list[str], sandbox: harness.Sandbox
    ) -> None:
        """Execute one plan line and assert the IF-0001 exit and effect of its mode."""
        models = fixtures.pull_entries(sandbox.read_text(fixtures.NIXLAB_PROFILE))
        self.assertTrue(models, "the nixlab profile names no model")
        host = self.flag_value(words, HOST_FLAG)
        self.assertIsNotNone(host, words)
        if mode == CHECK:
            installed = sandbox.run(["setup", "render", HOST_FLAG, host])
            self.assertExit(installed, 0)
        before = sandbox.snapshot()
        result = self.run_plan_line(
            sandbox,
            words,
            env={"FAKE_OLLAMA_LOG": str(sandbox.path(fixtures.OLLAMA_LOG))},
        )
        self.assertExit(result, 0)
        if mode in ("pull", "full"):
            self.assertEqual(
                sandbox.read_text(fixtures.OLLAMA_LOG).splitlines(),
                [f"pull {model}" for model in models],
                result.describe(),
            )
        else:
            self.assertMissing(sandbox, fixtures.OLLAMA_LOG, result)
        if mode in ("setup", "full"):
            for tool in self.tools_of(words):
                if tool not in TOOL_EFFECTS:
                    self.fail(f"{words[0]} line names an unknown tool: {tool!r}")
                for relpath in TOOL_EFFECTS[tool]:
                    self.assertExists(sandbox, relpath, result)
        if mode in ("render", CHECK):
            for target in fixtures.TARGETS:
                self.assertExists(sandbox, target, result)
            self.assertMissing(sandbox, fixtures.OPENCODE_AGENTSMD, result)
        if mode == CHECK:
            sandbox.assert_unchanged(before)
        if host == NONE_HOST:
            self.assertNotIn(
                PROVIDER_KEY,
                sandbox.read_text(fixtures.OPENCODE_TARGET),
                result.describe(),
            )

    # -- one real terminal (T-0181, T-0188…T-0190) ----------------------

    def run_in_a_pty(
        self,
        sandbox: harness.Sandbox,
        argv: list[str],
        *,
        steps: Sequence[PtyStep] = PTY_STEPS,
        env: Mapping[str, str | None] | None = None,
        timeout: float = PTY_TIMEOUT,
        window: tuple[int, int] = PTY_WINDOW,
        marks: list[int] | None = None,
    ) -> tuple[int, bytes]:
        """Run a subject entry point on a pty, play `steps`, return (status, bytes).

        The harness gives every command a piped stdio, which is what the picker
        refuses; these cases need a terminal, so they drive their own child.
        `window` is the (columns, lines) pair handed to `TIOCSWINSZ`; a step that
        is a pair resizes the pty and signals the child. `marks` receives the
        capture offset at which each step was played, so a case can slice the
        stream at a frame or a resize. The environment and the cwd still come
        from the sandbox, so nothing outside it is reachable (MOD-0001).
        """
        command = self._pty_command(sandbox, argv)
        master, slave = pty.openpty()
        try:
            self._pty_window(slave, window)
            try:
                process = subprocess.Popen(
                    command,
                    cwd=str(sandbox.path("repo")),
                    env=self._pty_env(sandbox, env),
                    stdin=slave,
                    stdout=slave,
                    stderr=slave,
                    start_new_session=True,
                )
            except OSError as exc:
                self.fail(f"cannot run {command} on a pty: {exc}")
        finally:
            os.close(slave)
        try:
            captured = self._read_pty(
                master, process, steps, timeout, window, marks
            )
            status = self._pty_status(process, timeout, captured)
        finally:
            os.close(master)
        return status, captured

    def pty_text(self, captured: bytes) -> str:
        """The captured pty bytes as text, for a failure message."""
        return captured.decode("utf-8", "replace")

    def screen(self, captured: bytes, window: tuple[int, int]) -> list[str]:
        """The screen a terminal would show after playing the captured stream.

        The painter addresses the cursor instead of repainting (screens.md), so a
        captured frame can no longer be read off one `\\e[H\\e[J` segment. Only
        what the picker uses is emulated: cursor addressing, the two erases, SGR,
        private-mode toggles, and printable text. The grid is the last window the
        pty had, because a resize repaints in full.
        """
        columns, lines = window
        grid = [[" "] * columns for _ in range(lines)]
        row = col = 0
        saved = (0, 0)
        text = self.pty_text(captured)
        position = 0
        for match in SCREEN_ESCAPE.finditer(text):
            row, col = self._screen_text(grid, text[position : match.start()], row, col)
            row, col, saved = self._screen_escape(
                grid, match.group(1), match.group(2), row, col, saved
            )
            position = match.end()
        self._screen_text(grid, text[position:], row, col)
        return ["".join(line) for line in grid]

    def assert_full_frame(
        self, screen: list[str], locale: str, report: str = ""
    ) -> None:
        """Assert the emulated screen is the full-window frame of `locale`."""
        top_left, top_right, bottom_left, bottom_right, edges = BORDERS[locale]
        self.assertEqual(len(screen), PTY_LINES, report)
        for line in screen:
            self.assertEqual(len(line), PTY_COLUMNS, f"{line!r}\n{report}")
            self.assertIn(line[0], edges, f"{line!r}\n{report}")
            self.assertIn(line[-1], edges, f"{line!r}\n{report}")
        self.assertTrue(screen[0].startswith(top_left), f"{screen[0]!r}\n{report}")
        self.assertTrue(screen[0].endswith(top_right), f"{screen[0]!r}\n{report}")
        self.assertTrue(
            screen[-1].startswith(bottom_left), f"{screen[-1]!r}\n{report}"
        )
        self.assertTrue(
            screen[-1].endswith(bottom_right), f"{screen[-1]!r}\n{report}"
        )

    @staticmethod
    def _screen_row(grid: list[list[str]], row: int) -> int:
        """Clamp `row`, scrolling the grid when the cursor leaves the bottom."""
        lines = len(grid)
        while row >= lines:
            grid.pop(0)
            grid.append([" "] * len(grid[0]))
            row -= 1
        return max(row, 0)

    @staticmethod
    def _screen_text(
        grid: list[list[str]], text: str, row: int, col: int
    ) -> tuple[int, int]:
        """Write printable text at the cursor, honouring CR, LF and backspace."""
        columns = len(grid[0])
        for char in text:
            if char == "\r":
                col = 0
            elif char == "\n":
                row = UiCases._screen_row(grid, row + 1)
            elif char == "\b":
                col = max(col - 1, 0)
            elif char == "\t":
                col = min((col // 8 + 1) * 8, columns - 1)
            elif char < " ":
                continue
            else:
                if col >= columns:
                    row = UiCases._screen_row(grid, row + 1)
                    col = 0
                grid[row][col] = char
                col += 1
        return row, col

    @staticmethod
    def _screen_escape(
        grid: list[list[str]],
        params: str,
        final: str,
        row: int,
        col: int,
        saved: tuple[int, int],
    ) -> tuple[int, int, tuple[int, int]]:
        """Apply one CSI sequence: cursor moves, erases, and the ignored rest."""
        lines = len(grid)
        columns = len(grid[0])
        numbers = [
            int(part) if part.isdigit() else 0
            for part in params.split(";")
        ] if params else []

        def count(position: int, default: int = 1) -> int:
            value = numbers[position] if len(numbers) > position else 0
            return value or default

        if final in ("H", "f"):
            row = min(count(0), lines) - 1
            col = min(count(1), columns) - 1
        elif final == "A":
            row = max(row - count(0), 0)
        elif final == "B":
            row = min(row + count(0), lines - 1)
        elif final == "C":
            col = min(col + count(0), columns - 1)
        elif final == "D":
            col = max(col - count(0), 0)
        elif final == "G":
            col = min(count(0), columns) - 1
        elif final == "d":
            row = min(count(0), lines) - 1
        elif final == "J":
            mode = numbers[0] if numbers else 0
            if mode == 2:
                for index in range(lines):
                    grid[index] = [" "] * columns
            elif mode == 1:
                for index in range(col + 1):
                    if index < columns:
                        grid[row][index] = " "
                for index in range(row):
                    grid[index] = [" "] * columns
            else:
                for index in range(col, columns):
                    grid[row][index] = " "
                for index in range(row + 1, lines):
                    grid[index] = [" "] * columns
        elif final == "K":
            mode = numbers[0] if numbers else 0
            if mode == 2:
                grid[row] = [" "] * columns
            elif mode == 1:
                for index in range(col + 1):
                    if index < columns:
                        grid[row][index] = " "
            else:
                for index in range(col, columns):
                    grid[row][index] = " "
        elif final == "s":
            saved = (row, col)
        elif final == "u":
            row, col = saved
        return max(row, 0), max(col, 0), saved

    def _pty_command(
        self, sandbox: harness.Sandbox, argv: list[str]
    ) -> list[str]:
        """The argv to execute for a program key, mirroring the harness table."""
        if not argv or argv[0] not in PTY_PROGRAMS:
            self.fail(f"the pty helper runs no program key {argv[0:1]!r}")
        tool, script = PTY_PROGRAMS[argv[0]]
        # `tools/bash` is a symlink to the host tool, so it is addressed through
        # the sandbox root the way the harness does, not through `path()`.
        executable = sandbox.root / harness.SANDBOX_TOOLS / tool
        return [str(executable), script, *argv[1:]]

    def _pty_env(
        self,
        sandbox: harness.Sandbox,
        env: Mapping[str, str | None] | None,
    ) -> dict[str, str]:
        """The sandbox environment with this run's overrides applied."""
        child = sandbox.env()
        for name, value in (env or {}).items():
            if value is None:
                child.pop(name, None)
            else:
                child[name] = value
        return child

    @staticmethod
    def _pty_window(fd: int, window: tuple[int, int]) -> None:
        """Give the pty the requested screen (screens.md geometry)."""
        columns, lines = window
        size = struct.pack("HHHH", lines, columns, 0, 0)
        fcntl.ioctl(fd, termios.TIOCSWINSZ, size)

    @staticmethod
    def _size_report(window: tuple[int, int]) -> bytes:
        """The cursor-position report a real terminal sends for `\\e[6n`."""
        columns, lines = window
        return f"\x1b[{lines};{columns}R".encode("ascii")

    def _run_step(
        self,
        master: int,
        process: subprocess.Popen,
        step: PtyStep,
        window: tuple[int, int],
    ) -> tuple[int, int]:
        """Perform one step: write a key group, or resize and signal the child.

        A resize step returns the window the rest of the run must report, because
        the picker re-measures after `SIGWINCH` and expects a fresh answer.
        """
        if isinstance(step, tuple):
            self._pty_window(master, step)
            try:
                os.killpg(process.pid, signal.SIGWINCH)
            except OSError:
                try:
                    process.send_signal(signal.SIGWINCH)
                except OSError:
                    pass
            return step
        try:
            os.write(master, step)
        except OSError:
            pass
        return window

    def _read_pty(
        self,
        master: int,
        process: subprocess.Popen,
        steps: Sequence[PtyStep],
        timeout: float,
        window: tuple[int, int],
        marks: list[int] | None,
    ) -> bytes:
        """Read the child's output until EOF, playing `steps` as it settles.

        A size query is answered as soon as it appears, with the window in force,
        because the script waits one second for it. A step runs only when the
        child has gone quiet, so the tty is in the picker's no-echo read and a
        keystroke cannot be echoed onto the frame; a step that produced no output
        is replayed after a longer interval. A child that has already exited is
        never written to, so no write can race a dead pty. A float step holds the
        next step until it elapses; the loop keeps answering size queries
        meanwhile, because a late reply would be read as the Esc key.
        """
        steps = tuple(steps)
        current = window
        index = 0
        sent = False
        sent_at = 0.0
        sent_len = -1
        hold_until = 0.0
        os.set_blocking(master, False)
        captured = bytearray()
        queries = 0
        replies = 0
        drawn_at = 0.0
        quiet_at = 0.0
        deadline = time.monotonic() + timeout
        while True:
            now = time.monotonic()
            if replies < queries and process.poll() is None:
                try:
                    os.write(master, self._size_report(current))
                except OSError:
                    pass
                replies += 1
            elif captured and process.poll() is None and index < len(steps):
                # A step must not arrive before the size report: the script's
                # `read -d R` would swallow it and fall back to the default
                # size. Without a query, steps wait out the script's read window.
                settled = queries > 0 or now - drawn_at >= PTY_QUERY_GRACE
                quiet = now - quiet_at >= PTY_QUIET
                replay = (
                    sent
                    and now - sent_at >= PTY_RETRY
                    and len(captured) == sent_len
                )
                if (
                    settled
                    and replies >= queries
                    and now >= hold_until
                    and (replay or (not sent and quiet))
                ):
                    step = steps[index]
                    if isinstance(step, float):
                        hold_until = now + step
                        index += 1
                    else:
                        current = self._run_step(master, process, step, current)
                        sent = True
                        sent_at = now
                        sent_len = len(captured)
                    if marks is not None:
                        marks.append(len(captured))
            remaining = deadline - now
            if remaining <= 0:
                self._kill_pty(process)
                stuck = (
                    f"step {steps[index]!r} drew nothing"
                    if sent and index < len(steps)
                    else "the child did not exit"
                )
                self.fail(
                    f"gave up after {timeout}s: {stuck}; captured:\n"
                    f"{self.pty_text(bytes(captured))}"
                )
            try:
                ready, _, _ = select.select([master], [], [], min(remaining, PTY_POLL))
            except OSError:
                break
            if not ready:
                continue
            try:
                chunk = os.read(master, PTY_CHUNK)
            except OSError:
                break
            if not chunk:
                break
            captured += chunk
            queries = bytes(captured).count(SIZE_QUERY)
            quiet_at = now
            if not drawn_at:
                drawn_at = now
            if sent and len(captured) > sent_len:
                index += 1
                sent = False
                sent_len = -1
        return bytes(captured)

    def _pty_status(
        self,
        process: subprocess.Popen,
        timeout: float,
        captured: bytes,
    ) -> int:
        """The child's status, or a failure carrying what the pty showed."""
        try:
            return process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            self._kill_pty(process)
            self.fail(
                f"the child outlived its pty; captured:\n{self.pty_text(captured)}"
            )

    @staticmethod
    def _kill_pty(process: subprocess.Popen) -> None:
        """Kill the child's whole group, so a stuck pty case cannot leak."""
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except OSError:
            process.kill()
        process.wait()

    # -- cases ----------------------------------------------------------

    def test_t0160_ui_without_a_terminal_is_refused(self) -> None:
        """T-0160: no TTY, with TERM=dumb or TERM=xterm, exits 1 and writes nothing."""
        for term in TERMS:
            with self.subTest(term=term):
                sandbox = self.sandbox(env={"TERM": term})
                before = sandbox.snapshot()
                result = sandbox.run(["setup", "ui"])
                self.assertExit(result, 1)
                self.assertOnStderr(NO_TTY_MESSAGE, result)
                sandbox.assert_unchanged(before)

    def test_t0161_the_plan_covers_every_mode_and_each_line_runs(self) -> None:
        """T-0161: five lines in mode order, every word plain, every line runs."""
        plan_sandbox = self.sandbox(env={"HOST_PROFILE": HOST})
        plan = self.print_plan(plan_sandbox)
        self.assertEqual([self.mode_of(words) for words in plan], list(MODES), plan)
        for words in plan:
            for word in words:
                # MOD-0004 rule 1 joins the tools and groups with `,`, so a list
                # word is the only one that carries a separator; every part of
                # it still matches the build-time charset (rule 5).
                for part in word.split(","):
                    self.assertRegex(part, PLAN_WORD, f"word {word!r} of {words}")
        for mode, words in zip(MODES, plan):
            with self.subTest(mode=mode, words=words):
                sandbox = self.sandbox(env={"HOST_PROFILE": HOST})
                self.assert_plan_effect(mode, words, sandbox)

    def test_t0162_no_host_plan_names_none_and_drops_host_modes(self) -> None:
        """T-0162: without a host every line says `--host none`; pull and full are absent."""
        sandbox = self.sandbox()
        plan = self.print_plan(sandbox)
        self.assertEqual(
            [self.mode_of(words) for words in plan],
            ["setup", "render", CHECK],
            plan,
        )
        heads = [words[0] for words in plan]
        self.assertNotIn("pull", heads, plan)
        self.assertNotIn("all", heads, plan)
        for mode, words in zip(("setup", "render", CHECK), plan):
            with self.subTest(mode=mode, words=words):
                self.assertEqual(self.flag_value(words, HOST_FLAG), NONE_HOST, words)
                fresh = self.sandbox()
                self.assert_plan_effect(mode, words, fresh)

    def test_t0163_a_group_seed_composes_the_group_and_links_only_it(self) -> None:
        """T-0163: `SKILL_GROUP=core` dumps `--group core`; running it links core only."""
        sandbox = self.sandbox(env={"SKILL_GROUP": CORE_GROUP, "HOST_PROFILE": HOST})
        plan = self.print_plan(sandbox)
        words = self.mode_words(plan, "setup")
        self.assertEqual(self.flag_value(words, GROUP_FLAG), CORE_GROUP, words)

        everything = sandbox.run(["setup", "link", "--group", "all"])
        self.assertExit(everything, 0)
        self.assertExists(
            sandbox, f"{fixtures.OPENCODE_SKILLS}/{WEB_SKILL}", everything
        )

        result = self.run_plan_line(sandbox, words)
        self.assertExit(result, 0)
        for skill in CORE_SKILLS:
            self.assertExists(sandbox, f"{fixtures.OPENCODE_SKILLS}/{skill}", result)
        self.assertMissing(sandbox, f"{fixtures.OPENCODE_SKILLS}/{WEB_SKILL}", result)
        self.assertMissing(
            sandbox, f"{fixtures.OPENCODE_COMMANDS}/{WEB_COMMAND}", result
        )

    def test_t0164_a_bad_seed_is_refused_by_name(self) -> None:
        """T-0164: an unknown host or group seed exits 1 naming it, writing nothing."""
        seeds = (
            (("--host", "nope"), "Unknown host"),
            (("--group", "nope"), "Unknown skill group"),
        )
        for args, message in seeds:
            with self.subTest(args=args):
                sandbox = self.sandbox()
                before = sandbox.snapshot()
                result = sandbox.run(["setup", "ui", *args, "--print-plan"])
                self.assertExit(result, 1)
                self.assertOnStderr(message, result)
                self.assertOnStderr("nope", result)
                sandbox.assert_unchanged(before)

    def test_t0165_the_check_line_reports_drift_with_exit_1(self) -> None:
        """T-0165: the check line is `render --check --host nixlab` and exits 1 on drift."""
        sandbox = self.sandbox(env={"HOST_PROFILE": HOST})
        plan = self.print_plan(sandbox)
        words = self.mode_words(plan, CHECK)
        self.assertEqual(words, ["render", CHECK_FLAG, HOST_FLAG, HOST], plan)

        installed = sandbox.run(["setup", "render", HOST_FLAG, HOST])
        self.assertExit(installed, 0)
        sandbox.append_text(fixtures.OPENCODE_TARGET, DRIFT_LINE)
        before = sandbox.snapshot()

        result = self.run_plan_line(sandbox, words)
        self.assertExit(result, 1)
        self.assertOnStdout("drift", result)
        sandbox.assert_unchanged(before)

    def test_t0166_the_dry_run_plan_writes_nothing_and_pulls_nothing(self) -> None:
        """T-0166: every line but check carries `--dry-run`; running them writes nothing."""
        plan_sandbox = self.sandbox(env={"HOST_PROFILE": HOST})
        plan = self.print_plan(plan_sandbox, DRY_RUN_FLAG)
        self.assertEqual([self.mode_of(words) for words in plan], list(MODES), plan)
        for words in plan:
            if self.mode_of(words) == CHECK:
                self.assertNotIn(DRY_RUN_FLAG, words, words)
            else:
                self.assertEqual(words[-1], DRY_RUN_FLAG, words)
        for words in plan:
            mode = self.mode_of(words)
            with self.subTest(mode=mode, words=words):
                sandbox = self.sandbox(env={"HOST_PROFILE": HOST})
                before = sandbox.snapshot()
                result = self.run_plan_line(
                    sandbox,
                    words,
                    env={"FAKE_OLLAMA_LOG": str(sandbox.path(fixtures.OLLAMA_LOG))},
                )
                if mode == CHECK:
                    # No target is installed, so the check reports drift.
                    self.assertExit(result, CHECK_ON_A_FRESH_TREE)
                else:
                    self.assertExit(result, 0)
                self.assertMissing(sandbox, fixtures.OLLAMA_LOG, result)
                sandbox.assert_unchanged(before)

    def test_t0167_the_tool_list_equals_the_help_list(self) -> None:
        """T-0167: the tools the plan names equal `setup.sh help`'s `Available:` list.

        The boxes start from detection, so the three config directories are
        created here; without them the plan would name only the tool the sandbox
        PATH detects (T-0182, T-0184).
        """
        sandbox = self.sandbox(env={"HOST_PROFILE": HOST})
        self.detect_tools(sandbox, TOOL_EFFECTS)
        help_result = sandbox.run(["setup", "help"])
        self.assertExit(help_result, 0)
        available = available_tools(help_result.stdout)
        self.assertEqual(available, set(TOOL_EFFECTS), help_result.describe())

        plan = self.print_plan(sandbox)
        offered: set[str] = set()
        for mode in ("setup", "full"):
            offered.update(self.tools_of(self.mode_words(plan, mode)))
        self.assertEqual(offered, available, f"plan: {plan}")

    def test_t0168_the_ui_script_parses_and_uses_no_bash4_construct(self) -> None:
        """T-0168: `bash -n scripts/setup-ui.sh` exits 0 and the static check is clean."""
        sandbox = self.sandbox(fakes=())
        result = sandbox.run(["bash", "-n", compat.UI_SH])
        self.assertExit(result, 0)
        findings = compat.violations(
            compat.read_checked_in(harness.REPO_ROOT, compat.UI_SH)
        )
        self.assertEqual(findings, [])
        for label, fixture in UI_RULE_FIXTURES:
            with self.subTest(rule=label, fixture=fixture.strip()):
                caught = compat.violations(fixture)
                self.assertEqual(len(caught), 1, caught)
                self.assertIn(label, caught[0])

    def test_t0169_the_seeds_start_the_same_selection(self) -> None:
        """T-0169: the environment seeds the plan and a flag wins over it."""
        sandbox = self.sandbox(
            env={"HOST_PROFILE": OTHER_HOST, "SKILL_GROUP": CORE_GROUP}
        )
        from_env = self.print_plan(sandbox)
        for words in from_env:
            self.assertEqual(self.flag_value(words, HOST_FLAG), OTHER_HOST, words)
        self.assertEqual(
            self.flag_value(self.mode_words(from_env, "setup"), GROUP_FLAG),
            CORE_GROUP,
            from_env,
        )

        from_flag = self.print_plan(
            sandbox, HOST_FLAG, HOST, GROUP_FLAG, WEB_GROUP
        )
        self.assertEqual(
            [self.mode_of(words) for words in from_flag], list(MODES), from_flag
        )
        for words in from_flag:
            self.assertEqual(self.flag_value(words, HOST_FLAG), HOST, words)
        for mode in ("setup", "full"):
            self.assertEqual(
                self.flag_value(self.mode_words(from_flag, mode), GROUP_FLAG),
                WEB_GROUP,
                from_flag,
            )

        fresh = self.sandbox()
        self.assert_plan_effect("setup", self.mode_words(from_flag, "setup"), fresh)

    def test_t0170_an_invalid_plan_word_and_a_failed_discovery_exit_2(self) -> None:
        """T-0170: an invalid plan word exits 2"""
        # A host stem the plan charset cannot carry: the composed line is not
        # split-safe, so the dump must refuse it.
        sandbox = self.sandbox(env={"HOST_PROFILE": SPACED_HOST})
        sandbox.write_text(SPACED_PROFILE, "{}\n")
        before = sandbox.snapshot()
        result = sandbox.run(["setup", "ui", "--print-plan"])
        self.assertExit(result, 2)
        self.assertOnStderr(INVALID_WORD_MESSAGE, result)
        self.assertOnStderr(SPACED_HOST, result)
        sandbox.assert_unchanged(before)

        # A group table that cannot be read is a discovery failure: exit 2 and
        # the helper's own stderr passed through.
        shimmed = self.sandbox()
        real = shimmed.read_text(SETUP_PATH)
        shimmed.write_text(SETUP_REAL_PATH, real)
        self.addCleanup(shimmed.write_text, SETUP_PATH, real)
        shimmed.write_text(SETUP_PATH, DISCOVERY_SHIM)
        result = shimmed.run(["setup", "ui", "--print-plan"])
        self.assertExit(result, 2)
        self.assertOnStderr(DISCOVERY_STDERR, result)
        self.assertOnStderr(DISCOVERY_MESSAGE, result)

    def test_t0171_a_group_seed_composes_the_list_groups_order(self) -> None:
        """T-0171: a group seed composes `--group` in `list-groups` order."""
        sandbox = self.sandbox(env={"HOST_PROFILE": HOST})
        groups = self.group_names(sandbox)
        self.assertEqual(groups, [CORE_GROUP, WEB_GROUP, NAS_GROUP], groups)

        seed = ",".join((NAS_GROUP, CORE_GROUP))
        self.assertEqual(seed, "nas,core", seed)
        plan = self.print_plan(sandbox, GROUP_FLAG, seed)
        words = self.mode_words(plan, "setup")
        self.assertEqual(
            self.flag_value(words, GROUP_FLAG),
            ",".join((CORE_GROUP, NAS_GROUP)),
            words,
        )

        result = self.run_plan_line(sandbox, words)
        self.assertExit(result, 0)
        self.assertEqual(
            children(sandbox, fixtures.OPENCODE_SKILLS),
            sorted(CORE_SKILLS + (NAS_SKILL,)),
            result.describe(),
        )
        self.assertEqual(
            children(sandbox, fixtures.OPENCODE_COMMANDS),
            list(CORE_COMMANDS),
            result.describe(),
        )

    def test_t0172_a_seed_naming_every_group_omits_the_flag(self) -> None:
        """T-0172: a seed naming every group omits `--group` from the plan."""
        sandbox = self.sandbox(env={"HOST_PROFILE": HOST})
        every = ",".join(self.group_names(sandbox))
        plan = self.print_plan(sandbox, GROUP_FLAG, every)
        self.assertEqual([self.mode_of(words) for words in plan], list(MODES), plan)
        for words in plan:
            self.assertNotIn(GROUP_FLAG, words, words)

        everything = self.mode_words(plan, "setup")
        self.assert_plan_effect("setup", everything, sandbox)
        self.assertEqual(
            children(sandbox, fixtures.OPENCODE_SKILLS),
            sorted(CORE_SKILLS + (WEB_SKILL, NAS_SKILL)),
            everything,
        )

    # -- K: default entry, detection, defaults (T-0180…T-0184) ----------

    def test_t0180_bare_setup_with_piped_stdio_still_runs_all(self) -> None:
        """T-0180: a piped `setup` with no command runs `all`, as it always did."""
        sandbox = self.sandbox(env={"HOST_PROFILE": HOST})
        models = fixtures.pull_entries(sandbox.read_text(fixtures.NIXLAB_PROFILE))
        self.assertTrue(models, "the nixlab profile names no model")
        result = sandbox.run(
            ["setup"],
            env={"FAKE_OLLAMA_LOG": str(sandbox.path(fixtures.OLLAMA_LOG))},
        )
        self.assertExit(result, 0)
        self.assertEqual(
            sandbox.read_text(fixtures.OLLAMA_LOG).splitlines(),
            [f"pull {model}" for model in models],
            result.describe(),
        )
        self.assertExists(sandbox, fixtures.OPENCODE_AGENTSMD, result)
        self.assertExists(sandbox, fixtures.OPENCODE_TARGET, result)

    def test_t0181_bare_setup_on_a_terminal_runs_the_ui(self) -> None:
        """T-0181: with no command on a pty, `setup` draws the full-screen UI and quits on `q`."""
        for locale in (UTF8_LOCALE, ASCII_LOCALE):
            with self.subTest(locale=locale):
                top_left = BORDERS[locale][0]
                sandbox = self.sandbox(env={"TERM": TERM_XTERM, "LC_ALL": locale})
                log = str(sandbox.path(fixtures.OLLAMA_LOG))
                before = sandbox.snapshot()
                status, captured = self.run_in_a_pty(
                    sandbox, ["setup"], env={"FAKE_OLLAMA_LOG": log}
                )
                report = f"pty output:\n{self.pty_text(captured)}"
                self.assertEqual(status, 0, report)
                self.assertIn(top_left.encode(), captured, report)
                if locale == ASCII_LOCALE:
                    self.assertNotIn(FRAME_UTF8.encode(), captured, report)
                self.assertNotIn(LINKED_MESSAGE.encode(), captured, report)
                self.assertFalse(sandbox.exists(fixtures.OLLAMA_LOG), report)
                sandbox.assert_unchanged(before)

                # The frame fills the 100x40 pty: every row is painted edge to
                # edge, the top border is the first row and the bottom border is
                # the last one. A centred or shorter frame fails each of these.
                self.assert_full_frame(self.screen(captured, PTY_WINDOW), locale, report)

    def test_t0182_a_detected_claude_alone_seeds_the_tool_boxes(self) -> None:
        """T-0182: only `~/.claude` detected → the plan names `claude` alone."""
        sandbox = self.sandbox(fakes=("ollama",), env={"HOST_PROFILE": HOST})
        self.detect_tools(sandbox, ("claude",))
        plan = self.print_plan(sandbox)
        for mode in ("setup", "full"):
            self.assertEqual(
                self.tools_of(self.mode_words(plan, mode)), ["claude"], plan
            )

        result = self.run_plan_line(sandbox, self.mode_words(plan, "setup"))
        self.assertExit(result, 0)
        self.assertExists(sandbox, fixtures.CLAUDE_TARGET, result)
        self.assertMissing(sandbox, fixtures.OPENCODE_TARGET, result)
        self.assertMissing(sandbox, fixtures.OPENCODE_AGENTSMD, result)

    def test_t0183_the_default_group_is_core_alone(self) -> None:
        """T-0183: with no group seed, `setup` and `full` carry `--group core`."""
        sandbox = self.sandbox(env={"HOST_PROFILE": HOST})
        plan = self.print_plan(sandbox)
        for mode in ("setup", "full"):
            self.assertEqual(
                self.flag_value(self.mode_words(plan, mode), GROUP_FLAG),
                CORE_GROUP,
                plan,
            )
        for mode in ("render", "pull", CHECK):
            self.assertNotIn(GROUP_FLAG, self.mode_words(plan, mode), plan)

    def test_t0184_binary_and_config_directory_both_count_as_detected(self) -> None:
        """T-0184: `command -v opencode`, or `~/.config/opencode`, detects it."""
        by_binary = self.sandbox(fakes=("opencode",), env={"HOST_PROFILE": HOST})
        by_binary_before = by_binary.snapshot()
        plan = self.print_plan(by_binary)
        for mode in ("setup", "full"):
            self.assertEqual(
                self.tools_of(self.mode_words(plan, mode)), ["opencode"], plan
            )
        by_binary.assert_unchanged(by_binary_before)

        by_directory = self.sandbox(fakes=("ollama",), env={"HOST_PROFILE": HOST})
        self.detect_tools(by_directory, ("opencode",))
        by_directory_before = by_directory.snapshot()
        plan = self.print_plan(by_directory)
        for mode in ("setup", "full"):
            self.assertEqual(
                self.tools_of(self.mode_words(plan, mode)), ["opencode"], plan
            )
        by_directory.assert_unchanged(by_directory_before)

    def test_t0185_no_tool_detected_checks_every_tool(self) -> None:
        """T-0185: no tool detected checks every tool."""
        sandbox = self.sandbox(fakes=(), env={"HOST_PROFILE": HOST})
        self.assertEqual(children(sandbox, "home"), [], "the probe must find nothing")
        plan = self.print_plan(sandbox)
        for mode in ("setup", "full"):
            self.assertEqual(
                self.tools_of(self.mode_words(plan, mode)), list(TOOL_EFFECTS), plan
            )

    def test_t0186_a_terminal_narrower_than_forty_columns_is_refused(self) -> None:
        """T-0186: a pty narrower than 40 columns exits 1 and paints no frame."""
        sandbox = self.sandbox(env={"TERM": TERM_XTERM, "LC_ALL": UTF8_LOCALE})
        before = sandbox.snapshot()
        status, captured = self.run_in_a_pty(
            sandbox, ["setup"], window=(NARROW_COLUMNS, PTY_LINES)
        )
        report = f"pty output:\n{self.pty_text(captured)}"
        self.assertEqual(status, 1, report)
        self.assertIn(NARROW_MESSAGE.encode(), captured, report)
        self.assertNotIn(FRAME_UTF8.encode(), captured, report)
        self.assertNotIn(ASCII_FRAME_RULE.encode(), captured, report)
        sandbox.assert_unchanged(before)

    def test_t0187_a_terminal_shorter_than_eight_rows_is_refused(self) -> None:
        """T-0187: a pty shorter than 8 rows exits 1 and paints no frame."""
        sandbox = self.sandbox(env={"TERM": TERM_XTERM, "LC_ALL": UTF8_LOCALE})
        before = sandbox.snapshot()
        status, captured = self.run_in_a_pty(
            sandbox, ["setup"], window=(PTY_COLUMNS, NARROW_ROWS)
        )
        report = f"pty output:\n{self.pty_text(captured)}"
        self.assertEqual(status, 1, report)
        self.assertIn(ROWS_MESSAGE.encode(), captured, report)
        self.assertNotIn(FRAME_UTF8.encode(), captured, report)
        self.assertNotIn(ASCII_FRAME_RULE.encode(), captured, report)
        sandbox.assert_unchanged(before)

    def test_t0188_a_cursor_move_repaints_only_two_rows(self) -> None:
        """T-0188: a cursor move repaints only two rows."""
        sandbox = self.sandbox(env={"TERM": TERM_XTERM, "LC_ALL": UTF8_LOCALE})
        marks: list[int] = []
        status, captured = self.run_in_a_pty(
            sandbox,
            ["setup"],
            steps=(b"j", b"q"),
            marks=marks,
            timeout=PTY_STEPS_TIMEOUT,
        )
        report = f"pty output:\n{self.pty_text(captured)}"
        self.assertEqual(status, 0, report)
        self.assertEqual(len(marks), 2, report)

        # Nothing after the first frame clears the screen: the move rewrites
        # rows in place.
        after_frame = self.pty_text(captured[marks[0] :])
        self.assertNotIn(REDRAW, after_frame, report)
        moves = [int(row) for row in CURSOR_MOVE.findall(after_frame)]
        self.assertEqual(len(moves), 2, report)

        before = self.screen(captured[: marks[0]], PTY_WINDOW)
        after = self.screen(captured, PTY_WINDOW)
        self.assert_full_frame(after, UTF8_LOCALE, report)

        def marker_row(lines: list[str]) -> int:
            rows = [index for index, line in enumerate(lines) if CURSOR_MARKER in line]
            self.assertEqual(len(rows), 1, f"marker rows: {rows}\n{report}")
            return rows[0]

        old_row = marker_row(before)
        new_row = marker_row(after)
        self.assertEqual(new_row, old_row + 1, report)
        self.assertEqual(sorted(moves), [old_row + 1, new_row + 1], report)

        # The screen is the same frame with the highlight one row lower: only
        # those two rows differ, and only by the cursor marker.
        for index, (was, is_now) in enumerate(zip(before, after)):
            if index in (old_row, new_row):
                continue
            self.assertEqual(was, is_now, f"row {index} was repainted\n{report}")
        for index in (old_row, new_row):
            self.assertEqual(
                before[index].replace(CURSOR_MARKER, " "),
                after[index].replace(CURSOR_MARKER, " "),
                f"row {index} changed beyond the marker\n{report}",
            )

    def test_t0189_a_resize_repaints_at_the_new_size(self) -> None:
        """T-0189: a resize repaints at the new size."""
        sandbox = self.sandbox(env={"TERM": TERM_XTERM, "LC_ALL": UTF8_LOCALE})
        marks: list[int] = []
        status, captured = self.run_in_a_pty(
            sandbox,
            ["setup"],
            window=START_WINDOW,
            steps=(PTY_WINDOW, b"q"),
            marks=marks,
            timeout=PTY_STEPS_TIMEOUT,
        )
        report = f"pty output:\n{self.pty_text(captured)}"
        self.assertEqual(status, 0, report)
        self.assertEqual(len(marks), 2, report)

        # The first frame is the 80x24 one, so it is narrower than the screen
        # the case asserts; the resize must be answered with a full repaint.
        first = self.screen(captured[: marks[0]], START_WINDOW)
        self.assertEqual(len(first), START_WINDOW[1], report)
        self.assertTrue(first[0].startswith(BORDERS[UTF8_LOCALE][0]), report)
        self.assertIn(REDRAW, self.pty_text(captured[marks[0] :]), report)
        self.assert_full_frame(
            self.screen(captured, PTY_WINDOW), UTF8_LOCALE, report
        )

    def test_t0190_shrinking_below_the_minimum_exits_1(self) -> None:
        """T-0190: shrinking below the minimum exits 1."""
        sandbox = self.sandbox(env={"TERM": TERM_XTERM, "LC_ALL": UTF8_LOCALE})
        before = sandbox.snapshot()
        marks: list[int] = []
        status, captured = self.run_in_a_pty(
            sandbox,
            ["setup"],
            window=START_WINDOW,
            steps=(SHRUNK_WINDOW,),
            marks=marks,
            timeout=PTY_STEPS_TIMEOUT,
        )
        report = f"pty output:\n{self.pty_text(captured)}"
        self.assertEqual(status, 1, report)
        self.assertIn(SHRUNK_MESSAGE.encode(), captured, report)
        self.assertEqual(len(marks), 1, report)
        # The 80x24 frame was painted before the resize; nothing is painted
        # after it, because there is no usable column layout.
        after_resize = self.pty_text(captured[marks[0] :])
        self.assertNotIn(FRAME_UTF8, after_resize, report)
        self.assertNotIn(ASCII_FRAME_RULE, after_resize, report)
        sandbox.assert_unchanged(before)

    def test_t0191_an_idle_screen_stays_open(self) -> None:
        """T-0191: an idle key-read tick does not quit."""
        sandbox = self.sandbox(env={"TERM": TERM_XTERM, "LC_ALL": UTF8_LOCALE})
        before = sandbox.snapshot()
        marks: list[int] = []
        status, captured = self.run_in_a_pty(
            sandbox,
            ["setup"],
            steps=(IDLE_WAIT, PTY_KEYS),
            marks=marks,
            timeout=PTY_STEPS_TIMEOUT,
        )
        report = f"pty output:\n{self.pty_text(captured)}"
        self.assertEqual(status, 0, report)
        # Two marks: the idle wait, then the quit key it had to survive.
        self.assertEqual(len(marks), 2, report)
        self.assert_full_frame(self.screen(captured, PTY_WINDOW), UTF8_LOCALE, report)
        sandbox.assert_unchanged(before)

    # -- remembered selection (T-0218…T-0228) ---------------------------

    def ui_run_rows(self, sandbox: harness.Sandbox, mode: str) -> int:
        """Rows above Run on Screen 1 for `mode`: command, host, dry, boxes."""
        rows = 2
        if mode != CHECK:
            rows += 1
        if mode in ("setup", "full"):
            rows += len(TOOL_EFFECTS) + len(self.group_names(sandbox))
        return rows

    def ui_keys_to_run(self, sandbox: harness.Sandbox, mode: str) -> bytes:
        """The key burst that cycles to `mode` and opens its review screen."""
        return (
            KEY_RIGHT * MODES.index(mode)
            + KEY_DOWN * self.ui_run_rows(sandbox, mode)
            + KEY_ENTER
        )

    def run_ui(
        self,
        sandbox: harness.Sandbox,
        args: Sequence[str] = (),
        *,
        mode: str = "setup",
        env: Mapping[str, str | None] | None = None,
    ) -> tuple[int, bytes]:
        """Drive the picker to a run of `mode`: review, run, return, quit."""
        overrides: dict[str, str | None] = {
            "TERM": TERM_XTERM,
            "LC_ALL": UTF8_LOCALE,
        }
        for name, value in (env or {}).items():
            overrides[name] = value
        steps = (
            self.ui_keys_to_run(sandbox, mode),
            KEY_ENTER,
            KEY_RETURN + KEY_QUIT,
        )
        return self.run_in_a_pty(
            sandbox,
            ["setup", "ui", *args],
            steps=steps,
            env=overrides,
            timeout=PTY_STEPS_TIMEOUT,
        )

    def test_t0218_the_remembered_selection_seeds_the_plan(self) -> None:
        """T-0218: `.ui-state` seeds host, tools, and groups; the plan reads it."""
        sandbox = self.sandbox(fakes=())
        sandbox.write_text(
            STATE_FILE, f"host={HOST}\ntools=claude\ngroups={WEB_GROUP}\n"
        )
        before = sandbox.snapshot()
        plan = self.print_plan(sandbox)
        sandbox.assert_unchanged(before)
        self.assertEqual([self.mode_of(words) for words in plan], list(MODES), plan)
        for words in plan:
            self.assertEqual(self.flag_value(words, HOST_FLAG), HOST, words)
        for mode in ("setup", "full"):
            words = self.mode_words(plan, mode)
            self.assertEqual(self.tools_of(words), ["claude"], plan)
            self.assertEqual(self.flag_value(words, GROUP_FLAG), WEB_GROUP, plan)

        result = self.run_plan_line(sandbox, self.mode_words(plan, "setup"))
        self.assertExit(result, 0)
        self.assertExists(sandbox, f"{fixtures.CLAUDE_SKILLS}/{WEB_SKILL}", result)
        self.assertExists(
            sandbox, f"{fixtures.CLAUDE_COMMANDS}/{WEB_COMMAND}", result
        )
        self.assertMissing(
            sandbox, f"{fixtures.CLAUDE_SKILLS}/{CORE_SKILLS[0]}", result
        )
        self.assertMissing(sandbox, fixtures.OPENCODE_TARGET, result)

    def test_t0219_flag_beats_env_beats_state(self) -> None:
        """T-0219: seed order is flag > environment > remembered state."""
        state = f"host={HOST}\ntools=claude\ngroups={WEB_GROUP}\n"

        seeded = self.sandbox(fakes=())
        seeded.write_text(STATE_FILE, state)
        before = seeded.snapshot()
        plan = self.print_plan(seeded)
        seeded.assert_unchanged(before)
        for words in plan:
            self.assertEqual(self.flag_value(words, HOST_FLAG), HOST, words)
        for mode in ("setup", "full"):
            words = self.mode_words(plan, mode)
            self.assertEqual(self.tools_of(words), ["claude"], plan)
            self.assertEqual(self.flag_value(words, GROUP_FLAG), WEB_GROUP, plan)

        environ = self.sandbox(
            fakes=(),
            env={"HOST_PROFILE": OTHER_HOST, "SKILL_GROUP": CORE_GROUP},
        )
        environ.write_text(STATE_FILE, state)
        before = environ.snapshot()
        plan = self.print_plan(environ)
        environ.assert_unchanged(before)
        for words in plan:
            self.assertEqual(self.flag_value(words, HOST_FLAG), OTHER_HOST, words)
        for mode in ("setup", "full"):
            words = self.mode_words(plan, mode)
            self.assertEqual(self.tools_of(words), ["claude"], plan)
            self.assertEqual(self.flag_value(words, GROUP_FLAG), CORE_GROUP, plan)

        flagged = self.sandbox(
            fakes=(),
            env={"HOST_PROFILE": OTHER_HOST, "SKILL_GROUP": CORE_GROUP},
        )
        flagged.write_text(STATE_FILE, state)
        before = flagged.snapshot()
        plan = self.print_plan(
            flagged, HOST_FLAG, HOST, GROUP_FLAG, NAS_GROUP
        )
        flagged.assert_unchanged(before)
        for words in plan:
            self.assertEqual(self.flag_value(words, HOST_FLAG), HOST, words)
        for mode in ("setup", "full"):
            words = self.mode_words(plan, mode)
            self.assertEqual(self.tools_of(words), ["claude"], plan)
            self.assertEqual(self.flag_value(words, GROUP_FLAG), NAS_GROUP, plan)

    def test_t0220_invalid_state_lines_fall_back_to_defaults(self) -> None:
        """T-0220: malformed lines and bad fields are ignored, never fatal."""
        bad = (
            "no-equals-sign\n"
            "unknown=web\n"
            "host=\n"
            "host=ghost\n"
            "tools=opencode,ghosttool\n"
            "groups=ghostgroup\n"
            "groups=all,core\n"
        )
        seeded = self.sandbox(fakes=())
        seeded.write_text(STATE_FILE, bad)
        before = seeded.snapshot()
        plan = self.print_plan(seeded)
        seeded.assert_unchanged(before)
        clean = self.sandbox(fakes=())
        self.assertEqual(plan, self.print_plan(clean), plan)
        self.assertEqual(
            self.flag_value(self.mode_words(plan, "setup"), GROUP_FLAG),
            CORE_GROUP,
            plan,
        )

        result = seeded.run(["setup", "ui", HOST_FLAG, "nope", "--print-plan"])
        self.assertExit(result, 1)
        self.assertOnStderr("Unknown host: nope", result)

    def test_t0221_duplicates_collapse_and_a_bad_field_is_dropped(self) -> None:
        """T-0221: duplicates collapse to one box; a bad field drops alone."""
        first = self.sandbox(fakes=())
        first.write_text(
            STATE_FILE,
            f"host={HOST}\ntools=opencode,opencode\ngroups={WEB_GROUP},ghost\n",
        )
        plan = self.print_plan(first)
        self.assertEqual(len(plan), len(MODES), plan)
        words = self.mode_words(plan, "setup")
        self.assertEqual(self.tools_of(words), ["opencode"], plan)
        self.assertEqual(self.flag_value(words, GROUP_FLAG), CORE_GROUP, plan)
        for words in plan:
            self.assertEqual(self.flag_value(words, HOST_FLAG), HOST, words)

        second = self.sandbox(fakes=())
        second.write_text(STATE_FILE, "tools=codex,opencode\ngroups=all\n")
        plan = self.print_plan(second)
        self.assertEqual(
            [self.mode_of(words) for words in plan],
            ["setup", "render", CHECK],
            plan,
        )
        words = self.mode_words(plan, "setup")
        self.assertEqual(self.tools_of(words), ["opencode", "codex"], plan)
        self.assertNotIn(GROUP_FLAG, words, plan)
        for words in plan:
            self.assertEqual(self.flag_value(words, HOST_FLAG), NONE_HOST, words)

    def test_t0222_a_successful_run_writes_the_state_file(self) -> None:
        """T-0222: an exit-0 non-dry run writes host, tools, and groups."""
        sandbox = self.sandbox(fakes=())
        self.detect_tools(sandbox, ("claude",))
        status, captured = self.run_ui(
            sandbox, ["--host", HOST, "--group", WEB_GROUP]
        )
        report = f"pty output:\n{self.pty_text(captured)}"
        self.assertEqual(status, 0, report)
        self.assertIn(b"linked. Restart the tools.", captured, report)
        self.assertEqual(
            sandbox.read_text(STATE_FILE),
            f"host={HOST}\ntools=claude\ngroups={WEB_GROUP}\n",
            report,
        )
        self.assertTrue(sandbox.exists(fixtures.CLAUDE_TARGET), report)

    def test_t0223_a_dry_run_writes_no_state(self) -> None:
        """T-0223: a dry run exits 0 and leaves `.ui-state` absent."""
        sandbox = self.sandbox(fakes=())
        self.detect_tools(sandbox, ("claude",))
        before = sandbox.snapshot()
        status, captured = self.run_ui(sandbox, ["--dry-run", "--host", HOST])
        report = f"pty output:\n{self.pty_text(captured)}"
        self.assertEqual(status, 0, report)
        self.assertIn(b"linked. Restart the tools.", captured, report)
        self.assertFalse(sandbox.exists(STATE_FILE), report)
        sandbox.assert_unchanged(before)

    def test_t0224_a_clean_check_run_writes_no_state(self) -> None:
        """T-0224: `check` exits 0 on a clean tree and writes no `.ui-state`."""
        sandbox = self.sandbox(env={"HOST_PROFILE": HOST})
        installed = sandbox.run(["setup", "render", HOST_FLAG, HOST])
        self.assertExit(installed, 0)
        before = sandbox.snapshot()
        status, captured = self.run_ui(sandbox, mode=CHECK)
        report = f"pty output:\n{self.pty_text(captured)}"
        self.assertEqual(status, 0, report)
        self.assertIn(b"no drift.", captured, report)
        self.assertFalse(sandbox.exists(STATE_FILE), report)
        sandbox.assert_unchanged(before)

    def test_t0225_a_failed_run_and_a_quit_write_no_state(self) -> None:
        """T-0225: a failed child and a quit from the menu write no state."""
        failing = self.sandbox(fakes=())
        self.detect_tools(failing, ("claude",))
        failing.remove(fixtures.RENDER_HELPER)
        before = failing.snapshot()
        status, captured = self.run_ui(failing, ["--host", HOST])
        report = f"pty output:\n{self.pty_text(captured)}"
        self.assertEqual(status, 0, report)
        self.assertIn(b"failed - see output above", captured, report)
        self.assertFalse(failing.exists(STATE_FILE), report)
        failing.assert_unchanged(before)

        quitting = self.sandbox(fakes=())
        status, captured = self.run_in_a_pty(
            quitting,
            ["setup"],
            steps=(KEY_QUIT,),
            env={"TERM": TERM_XTERM, "LC_ALL": UTF8_LOCALE},
            timeout=PTY_STEPS_TIMEOUT,
        )
        report = f"pty output:\n{self.pty_text(captured)}"
        self.assertEqual(status, 0, report)
        self.assertFalse(quitting.exists(STATE_FILE), report)

    def test_t0226_a_directory_or_symlink_state_path_is_ignored(self) -> None:
        """T-0226: a directory or symlink at `.ui-state` leaves the run untouched."""
        directory = self.sandbox(fakes=())
        self.detect_tools(directory, ("claude",))
        directory.write_text(f"{STATE_FILE}/keep", "")
        status, captured = self.run_ui(directory, ["--host", HOST])
        report = f"pty output:\n{self.pty_text(captured)}"
        self.assertEqual(status, 0, report)
        self.assertIn(b"linked. Restart the tools.", captured, report)
        self.assertTrue(directory.path(STATE_FILE).is_dir(), report)
        self.assertTrue(directory.exists(f"{STATE_FILE}/keep"), report)

        linked = self.sandbox(fakes=())
        self.detect_tools(linked, ("claude",))
        linked.write_text("elsewhere.txt", "keep\n")
        linked.symlink(STATE_FILE, str(linked.path("elsewhere.txt")))
        status, captured = self.run_ui(linked, ["--host", HOST])
        report = f"pty output:\n{self.pty_text(captured)}"
        self.assertEqual(status, 0, report)
        self.assertIn(b"linked. Restart the tools.", captured, report)
        self.assertEqual(linked.read_text("elsewhere.txt"), "keep\n", report)
        self.assertTrue(linked.path(STATE_FILE).is_symlink(), report)

        # Root ignores the directory mode, so the failed open needs a non-root
        # user. The write must fail without a stray stderr line.
        if os.geteuid() != 0:
            readonly = self.sandbox(fakes=())
            self.detect_tools(readonly, ("claude",))
            readonly.chmod("repo", 0o555)
            self.addCleanup(readonly.chmod, "repo", 0o755)
            status, captured = self.run_ui(readonly, ["--host", HOST])
            report = f"pty output:\n{self.pty_text(captured)}"
            self.assertEqual(status, 0, report)
            self.assertIn(b"linked. Restart the tools.", captured, report)
            self.assertNotIn(b"Permission denied", captured, report)
            self.assertFalse(readonly.exists(STATE_FILE), report)

    def test_t0227_unused_fields_keep_their_previous_value(self) -> None:
        """T-0227: a render run replaces host and keeps tools and groups."""
        sandbox = self.sandbox(fakes=())
        self.detect_tools(sandbox, ("claude",))
        sandbox.write_text(
            STATE_FILE, f"host={NONE_HOST}\ntools=claude\ngroups={WEB_GROUP}\n"
        )
        status, captured = self.run_ui(sandbox, ["--host", HOST], mode="render")
        report = f"pty output:\n{self.pty_text(captured)}"
        self.assertEqual(status, 0, report)
        self.assertEqual(
            sandbox.read_text(STATE_FILE),
            f"host={HOST}\ntools=claude\ngroups={WEB_GROUP}\n",
            report,
        )

    def test_t0228_groups_all_includes_a_group_added_later(self) -> None:
        """T-0228: `groups=all` checks a group added after it was written."""
        sandbox = self.sandbox(fakes=())
        state = f"host={HOST}\ntools=opencode\ngroups={GROUP_ALL}\n"
        sandbox.write_text(STATE_FILE, state)
        plan = self.print_plan(sandbox)
        self.assertNotIn(GROUP_FLAG, self.mode_words(plan, "setup"), plan)

        source = sandbox.read_text("repo/setup.sh")
        self.assertIn(GROUP_NAMES_LINE, source)
        self.assertIn(GROUP_COMMANDS_ANCHOR, source)
        source = source.replace(GROUP_NAMES_LINE, GROUP_NAMES_WITH_EXTRA, 1)
        source = source.replace(
            GROUP_COMMANDS_ANCHOR, GROUP_COMMANDS_WITH_EXTRA, 1
        )
        sandbox.write_text("repo/setup.sh", source)
        sandbox.write_text(
            "repo/skills/extra/demo/SKILL.md",
            "---\nname: demo\ndescription: demo group member\n---\n",
        )
        plan = self.print_plan(sandbox)
        setup = self.mode_words(plan, "setup")
        self.assertNotIn(GROUP_FLAG, setup, plan)
        result = self.run_plan_line(sandbox, setup)
        self.assertExit(result, 0)
        self.assertExists(sandbox, f"{fixtures.OPENCODE_SKILLS}/demo", result)
        self.assertEqual(sandbox.read_text(STATE_FILE), state)

        # The write side: checking every group box stores the value `all`.
        write = self.sandbox(fakes=())
        self.detect_tools(write, ("claude",))
        status, captured = self.run_in_a_pty(
            write,
            ["setup", "ui", "--host", HOST],
            steps=(CHECK_ALL_GROUPS_KEYS, KEY_ENTER, KEY_RETURN + KEY_QUIT),
            env={"TERM": TERM_XTERM, "LC_ALL": UTF8_LOCALE},
            timeout=PTY_STEPS_TIMEOUT,
        )
        report = f"pty output:\n{self.pty_text(captured)}"
        self.assertEqual(status, 0, report)
        self.assertEqual(
            write.read_text(STATE_FILE),
            f"host={HOST}\ntools=claude\ngroups={GROUP_ALL}\n",
            report,
        )

    def test_t0229_pull_and_full_write_their_fields(self) -> None:
        """T-0229: a successful `pull` writes host only; `full` writes all three."""
        pulling = self.sandbox()
        log = str(pulling.path(fixtures.OLLAMA_LOG))
        status, captured = self.run_ui(
            pulling, ["--host", HOST], mode="pull", env={"FAKE_OLLAMA_LOG": log}
        )
        report = f"pty output:\n{self.pty_text(captured)}"
        self.assertEqual(status, 0, report)
        self.assertEqual(pulling.read_text(STATE_FILE), f"host={HOST}\n", report)
        self.assertTrue(pulling.exists(fixtures.OLLAMA_LOG), report)

        everything = self.sandbox()
        log = str(everything.path(fixtures.OLLAMA_LOG))
        status, captured = self.run_ui(
            everything,
            ["--host", HOST],
            mode="full",
            env={"FAKE_OLLAMA_LOG": log},
        )
        report = f"pty output:\n{self.pty_text(captured)}"
        self.assertEqual(status, 0, report)
        self.assertEqual(
            everything.read_text(STATE_FILE),
            f"host={HOST}\ntools=opencode\ngroups={CORE_GROUP}\n",
            report,
        )
        self.assertTrue(everything.exists(fixtures.OLLAMA_LOG), report)

    def test_t0230_r_opens_the_review_screen(self) -> None:
        """T-0230: `r` on Screen 1 opens review from any row; it is inert there."""
        sandbox = self.sandbox(fakes=())
        self.detect_tools(sandbox, ("claude",))
        marks: list[int] = []
        steps: tuple[PtyStep, ...] = (
            KEY_DOWN + b"r",
            b"r" + KEY_ENTER,
            KEY_RETURN + KEY_QUIT,
        )
        status, captured = self.run_in_a_pty(
            sandbox,
            ["setup", "ui", "--host", HOST, "--group", WEB_GROUP],
            steps=steps,
            env={"TERM": TERM_XTERM, "LC_ALL": UTF8_LOCALE},
            marks=marks,
            timeout=PTY_STEPS_TIMEOUT,
        )
        report = f"pty output:\n{self.pty_text(captured)}"
        self.assertEqual(status, 0, report)
        self.assertEqual(len(marks), len(steps), report)
        review = self.pty_text(captured[marks[0] : marks[1]])
        self.assertIn("review", review, report)
        self.assertIn(HOST, review, report)
        self.assertIn("claude", review, report)
        self.assertNotIn("linked. Restart the tools.", review, report)
        after = self.pty_text(captured[marks[1] : marks[2]])
        self.assertIn("linked. Restart the tools.", after, report)
        self.assertEqual(
            sandbox.read_text(STATE_FILE),
            f"host={HOST}\ntools=claude\ngroups={WEB_GROUP}\n",
            report,
        )
