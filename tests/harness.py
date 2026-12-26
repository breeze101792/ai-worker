"""MOD-0001 — sandbox harness for the black-box end-to-end suite.

One `Sandbox` per test case: a temporary directory holding a copy of the working
tree, a throwaway `HOME`, the requested fake binaries, symlinks to the fixed
host tool set, and a `TMPDIR`. Every command runs with a closed environment, so
no case can reach the real `HOME`, the real working tree, or a real
`ollama`/`opencode`.

See `docs/architecture/modules/harness.md` and
`docs/architecture/data-model.md`.
"""

from __future__ import annotations

import functools
import hashlib
import json
import os
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
FAKES_DIR = TESTS_DIR / "fakes"

# A-5: the only external commands the scripts call.
TOOL_NAMES = (
    "bash",
    "python3",
    "basename",
    "dirname",
    "readlink",
    "mkdir",
    "rm",
    "mv",
    "ln",
    "cat",
)
FAKE_NAMES = ("ollama", "opencode")
DEFAULT_FAKES = FAKE_NAMES

SANDBOX_PREFIX = "cw-test-"
SANDBOX_HOME = "home"
SANDBOX_REPO = "repo"
SANDBOX_BIN = "bin"
SANDBOX_TOOLS = "tools"
SANDBOX_TMP = "tmp"
SANDBOX_MARKER = ".sandbox"
SANDBOX_MARKER_TEXT = "claude-worker test sandbox: owned by tests/harness.py\n"
ENV_FILE = "env.json"
SANDBOX_CUSTOM = "custom_llm"
SNAPSHOT_ROOTS = (SANDBOX_HOME, SANDBOX_REPO, SANDBOX_BIN, SANDBOX_CUSTOM)

# Root-anchored copy exclusions: `codex/skills/docs` is kept.
ROOT_EXCLUDES = frozenset(
    {".git", ".claude", ".codex", ".omx", ".ui-state", "docs", "tests"}
)
CACHE_DIR = "__pycache__"

FAKE_MODE = 0o755
SETUP_SCRIPT = "setup.sh"
RENDER_SCRIPT = "scripts/render-configs.py"
SYNC_SCRIPT = "scripts/sync-agents.py"
PROGRAMS = {
    "setup": ("bash", SETUP_SCRIPT),
    "render": ("python3", RENDER_SCRIPT),
    "sync": ("python3", SYNC_SCRIPT),
}
COMMAND_TIMEOUT = 60.0
PERMISSION_BITS = 0o7777
MAX_REPORTED_CHANGES = 20
KEEP_SANDBOX_VAR = "KEEP_SANDBOX"
# The opt-in gate ADR-0005 puts in front of the one sanctioned guard exception.
REAL_VERIFY_VAR = "RUN_REAL_VERIFY"
REAL_VERIFY_ENABLE = "1"
LOCALE_CANDIDATES = ("C.UTF-8", "C")
OUTPUT_ENCODING = "utf-8"
OUTPUT_ERRORS = "replace"

ENTRY_FIELDS = ("kind", "mode", "size", "mtime_ns", "digest", "link")


# -- helpers -----------------------------------------------------------


def _inside(path: Path, parent: Path) -> bool:
    """True when `path` is `parent` or lies below it, compared lexically."""
    try:
        Path(path).relative_to(parent)
    except ValueError:
        return False
    return True


def _real_location(path: Path) -> Path:
    """`realpath` of `path`: every existing component resolved, links followed."""
    return Path(os.path.realpath(path))


@functools.cache
def _sandbox_locale() -> str:
    """The UTF-8 locale the sandbox uses, falling back to `C` (data-model.md)."""
    for candidate in LOCALE_CANDIDATES:
        probe = subprocess.run(
            [sys.executable, "-c", "pass"],
            env={"LC_ALL": candidate, "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True,
            encoding=OUTPUT_ENCODING,
            errors=OUTPUT_ERRORS,
        )
        if probe.returncode == 0 and not probe.stderr:
            return candidate
    return LOCALE_CANDIDATES[-1]


def _resolved_tool(name: str) -> Path:
    found = shutil.which(name)
    if found is None:
        raise HarnessError(
            f"required host tool {name!r} is not on PATH; the sandbox cannot be built"
        )
    return Path(found)


def _copy_ignore(directory: str, names: list[str]) -> set[str]:
    """The copy exclusions, anchored at the repository root (data-model.md)."""
    try:
        at_root = _real_location(Path(directory)) == REPO_ROOT
    except OSError:
        at_root = False
    ignored: set[str] = set()
    for name in names:
        if name == CACHE_DIR:
            ignored.add(name)
        elif at_root and name in ROOT_EXCLUDES:
            ignored.add(name)
    return ignored


def _entry_for(path: Path) -> Entry:
    info = os.lstat(path)
    kind = "file"
    link = ""
    digest = ""
    size = 0
    if stat.S_ISLNK(info.st_mode):
        kind = "link"
        link = os.readlink(path)
    elif stat.S_ISDIR(info.st_mode):
        kind = "dir"
    else:
        size = info.st_size
        digest = _digest(path)
    return Entry(
        kind=kind,
        mode=stat.S_IMODE(info.st_mode) & PERMISSION_BITS,
        size=size,
        mtime_ns=info.st_mtime_ns,
        digest=digest,
        link=link,
    )


def _digest(path: Path) -> str:
    hasher = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _kill_group(process: subprocess.Popen) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except OSError:
        process.kill()
    process.communicate()


class HarnessError(Exception):
    """A guard refused to run a command, or the sandbox is not ready."""


@dataclass(frozen=True)
class Entry:
    """One snapshot entry: what the sandbox tree contains at one path."""

    kind: str
    mode: int
    size: int
    mtime_ns: int
    digest: str
    link: str

    def differences(self, other: "Entry") -> list[str]:
        """The field names in which this entry and `other` differ."""
        return [
            name
            for name in ENTRY_FIELDS
            if getattr(self, name) != getattr(other, name)
        ]


@dataclass(frozen=True)
class RunResult:
    """The outcome of one command run inside a sandbox."""

    argv: list[str]
    cwd: Path
    returncode: int
    stdout: str
    stderr: str

    def describe(self) -> str:
        """A failure message carrying argv, cwd, exit status and both streams."""
        return (
            f"command: {self.argv}\n"
            f"cwd:     {self.cwd}\n"
            f"exit:    {self.returncode}\n"
            f"--- stdout ---\n{self.stdout}"
            f"--- stderr ---\n{self.stderr}"
            f"--- end ---\n"
        )


class Sandbox:
    """One throwaway repository copy, `HOME`, `PATH` and `TMPDIR`."""

    def __init__(self, root: Path, env_patch: Mapping[str, str | None]) -> None:
        self.root = root
        self._patch = dict(env_patch)
        self._sanctioned_fakes: set[str] = set()
        self._sanctioned_paths: list[str] = []
        self._locale = _sandbox_locale()

    # -- construction ---------------------------------------------------

    @classmethod
    def create(
        cls,
        fakes: Sequence[str] = DEFAULT_FAKES,
        env: Mapping[str, str] | None = None,
    ) -> "Sandbox":
        """Build the sandbox tree and return it ready to run commands."""
        tools = {name: _resolved_tool(name) for name in TOOL_NAMES}
        for name in fakes:
            if name not in FAKE_NAMES:
                raise HarnessError(
                    f"unknown fake {name!r};"
                    f" choose from {', '.join(FAKE_NAMES)}"
                )
            if not (FAKES_DIR / name).is_file():
                raise HarnessError(f"fake binary missing: {FAKES_DIR / name}")

        root = Path(tempfile.mkdtemp(prefix=SANDBOX_PREFIX))
        sandbox = cls(root, env or {})
        try:
            (root / SANDBOX_MARKER).write_text(
                SANDBOX_MARKER_TEXT, encoding="utf-8", newline="\n"
            )
            (root / SANDBOX_HOME).mkdir()
            (root / SANDBOX_BIN).mkdir()
            (root / SANDBOX_TOOLS).mkdir()
            (root / SANDBOX_TMP).mkdir()
            shutil.copytree(
                REPO_ROOT,
                root / SANDBOX_REPO,
                ignore=_copy_ignore,
                symlinks=True,
            )
            for name in fakes:
                destination = root / SANDBOX_BIN / name
                shutil.copyfile(FAKES_DIR / name, destination)
                os.chmod(destination, FAKE_MODE)
            for name, target in tools.items():
                os.symlink(target, root / SANDBOX_TOOLS / name)
            sandbox._write_env_file()
        except BaseException:
            shutil.rmtree(root, ignore_errors=True)
            raise
        return sandbox

    # -- paths ----------------------------------------------------------

    def path(self, relpath: str) -> Path:
        """Resolve a sandbox-relative path, refusing one that leaves the sandbox.

        The check is on the real location: a fixture symlink inside the sandbox
        that points outside cannot be used to read or write outside either.
        """
        candidate = Path(os.path.normpath(os.path.join(str(self.root), relpath)))
        if not _inside(candidate, self.root):
            raise HarnessError(
                f"{relpath!r} resolves to {candidate}, outside the sandbox {self.root}"
            )
        root_real = _real_location(self.root)
        if not _inside(_real_location(candidate), root_real):
            raise HarnessError(
                f"{relpath!r} resolves to {_real_location(candidate)},"
                f" outside the sandbox {self.root}"
            )
        if candidate != self.root and not _inside(
            _real_location(candidate.parent), root_real
        ):
            raise HarnessError(
                f"{relpath!r} reaches outside the sandbox {self.root}"
                f" through {_real_location(candidate.parent)}"
            )
        return candidate

    def read_text(self, relpath: str) -> str:
        return self.path(relpath).read_text(encoding="utf-8")

    def write_text(self, relpath: str, text: str) -> None:
        target = self.path(relpath)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")

    def append_text(self, relpath: str, text: str) -> None:
        target = self.path(relpath)
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "a", encoding="utf-8", newline="\n") as handle:
            handle.write(text)

    def symlink(self, relpath: str, target: str) -> None:
        link = self.path(relpath)
        link.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(target, link)

    def readlink(self, relpath: str) -> str:
        return os.readlink(self.path(relpath))

    def remove(self, relpath: str) -> None:
        target = self.path(relpath)
        if target.is_symlink():
            target.unlink()
        elif target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()

    def chmod(self, relpath: str, mode: int) -> None:
        """Change permission bits, never following a symlink (MOD-0001)."""
        target = self.path(relpath)
        try:
            os.chmod(target, mode, follow_symlinks=False)
        except NotImplementedError:
            # Linux cannot change a link's own mode; a regular file is safe.
            if target.is_symlink():
                raise HarnessError(
                    f"cannot change the mode of the link {relpath}"
                    " without following it"
                ) from None
            os.chmod(target, mode)

    def set_mtime(self, relpath: str, seconds: float) -> None:
        os.utime(self.path(relpath), (seconds, seconds), follow_symlinks=False)

    def exists(self, relpath: str) -> bool:
        target = self.path(relpath)
        return target.exists() or target.is_symlink()

    # -- environment ----------------------------------------------------

    def env(self) -> dict[str, str]:
        """The child environment: the closed table patched by the case."""
        env = {
            "HOME": str(self.root / SANDBOX_HOME),
            "PATH": os.pathsep.join(
                [
                    str(self.root / SANDBOX_BIN),
                    str(self.root / SANDBOX_TOOLS),
                    *self._sanctioned_paths,
                ]
            ),
            "TMPDIR": str(self.root / SANDBOX_TMP),
            "PYTHONDONTWRITEBYTECODE": "1",
            "TERM": "dumb",
            "NO_COLOR": "1",
            "LC_ALL": self._locale,
        }
        for name, value in self._patch.items():
            if value is None:
                env.pop(name, None)
            else:
                env[name] = value
        return env

    def _write_env_file(self) -> None:
        (self.root / ENV_FILE).write_text(
            json.dumps(self._patch, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    def sanction_host_fake(self, name: str, binary: str) -> None:
        """Place the host binary in `<sb>/bin` as the one guard-4 exception.

        ADR-0005 sanctions exactly one such link, for the opt-in real-verify
        case (T-0150), so the gate is checked here too: without
        `RUN_REAL_VERIFY=1` the request is refused. Only the binary's own
        directory joins `PATH`, and only this name skips guard 4.
        """
        if os.environ.get(REAL_VERIFY_VAR) != REAL_VERIFY_ENABLE:
            raise HarnessError(
                f"sanction_host_fake needs {REAL_VERIFY_VAR}={REAL_VERIFY_ENABLE};"
                " it is the opt-in real-verify exception (ADR-0005)"
            )
        if name not in FAKE_NAMES:
            raise HarnessError(
                f"unknown fake {name!r};"
                f" choose from {', '.join(FAKE_NAMES)}"
            )
        resolved = Path(binary).resolve()
        if not resolved.is_file():
            raise HarnessError(f"host binary is not a file: {binary}")
        destination = self.root / SANDBOX_BIN / name
        if destination.is_symlink() or destination.exists():
            destination.unlink()
        os.symlink(str(resolved), destination)
        self._sanctioned_fakes.add(name)
        parent = str(resolved.parent)
        if parent not in self._sanctioned_paths:
            self._sanctioned_paths.append(parent)

    # -- running --------------------------------------------------------

    def run(
        self,
        argv: Sequence[str],
        *,
        env: Mapping[str, str | None] | None = None,
        timeout: float = COMMAND_TIMEOUT,
    ) -> RunResult:
        """Run one subject entry point inside the sandbox."""
        argv = list(argv)
        child = self._child_env(env)
        self._check_guards(child)
        command, reported = self._command(argv)
        try:
            process = subprocess.Popen(
                command,
                cwd=str(self.root / SANDBOX_REPO),
                env=child,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                encoding=OUTPUT_ENCODING,
                errors=OUTPUT_ERRORS,
                start_new_session=True,
            )
        except OSError as exc:
            raise HarnessError(f"cannot run {command}: {exc}") from None
        try:
            stdout, stderr = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_group(process)
            raise HarnessError(
                f"{command} did not finish within {timeout}s in {self.root}"
            ) from None
        return RunResult(
            argv=reported,
            cwd=self.root / SANDBOX_REPO,
            returncode=process.returncode,
            stdout=stdout,
            stderr=stderr,
        )

    def _child_env(self, overrides: Mapping[str, str | None] | None) -> dict[str, str]:
        child = self.env()
        for name, value in (overrides or {}).items():
            if value is None:
                child.pop(name, None)
            else:
                child[name] = value
        return child

    def _command(self, argv: Sequence[str]) -> tuple[list[str], list[str]]:
        """The argv to execute, and the argv to report in a failure message."""
        if not argv:
            raise HarnessError("run() needs an argv; the program key is missing")
        key = argv[0]
        if key == "bash":
            tool, prefix = "bash", []
        elif key in PROGRAMS:
            tool, script = PROGRAMS[key]
            prefix = [script]
        else:
            raise HarnessError(
                f"unknown program key {key!r};"
                " expected setup, render, sync, or bash"
            )
        executable = self.root / SANDBOX_TOOLS / tool
        return [str(executable), *prefix, *argv[1:]], [tool, *prefix, *argv[1:]]

    # -- invariants -----------------------------------------------------

    def _check_guards(self, child: Mapping[str, str]) -> None:
        # Resolved on both sides: on macOS TMPDIR sits under the `/var` symlink.
        root = _real_location(self.root)
        home = _real_location(Path(child["HOME"]))
        if not _inside(home, root):
            raise HarnessError(
                f"HOME {child['HOME']!r} is not under the sandbox {self.root}"
            )
        repo = self.root / SANDBOX_REPO
        if not _inside(_real_location(repo), root):
            raise HarnessError(f"cwd {repo} is not under the sandbox {self.root}")
        entries = child["PATH"].split(os.pathsep)
        expected = [
            str(self.root / SANDBOX_BIN),
            str(self.root / SANDBOX_TOOLS),
        ]
        if entries[: len(expected)] != expected:
            raise HarnessError(
                f"PATH {child['PATH']!r} does not start with"
                f" {os.pathsep.join(expected)!r}"
            )
        for extra in entries[len(expected) :]:
            if extra not in self._sanctioned_paths:
                raise HarnessError(
                    f"PATH {child['PATH']!r} carries the host entry {extra!r}"
                )
        bin_dir = _real_location(self.root / SANDBOX_BIN)
        for name in FAKE_NAMES:
            if name in self._sanctioned_fakes:
                continue
            found = shutil.which(name, path=child["PATH"])
            if found is not None and not _inside(
                _real_location(Path(found)), bin_dir
            ):
                raise HarnessError(
                    f"{name!r} resolves to {found}, outside {self.root / SANDBOX_BIN}"
                )
            placed = self.root / SANDBOX_BIN / name
            if placed.is_symlink() and not _inside(
                _real_location(placed), bin_dir
            ):
                raise HarnessError(
                    f"<sb>/bin/{name} resolves to {placed.resolve()},"
                    " outside the sandbox"
                )
        tmpdir = _real_location(Path(child["TMPDIR"]))
        if tmpdir != _real_location(self.root / SANDBOX_TMP):
            raise HarnessError(
                f"TMPDIR {child['TMPDIR']!r} is not {str(self.root / SANDBOX_TMP)!r}"
            )

    # -- snapshots ------------------------------------------------------

    def snapshot(self) -> dict[str, Entry]:
        """Capture every entry under `home/`, `repo/`, and `bin/`.

        `tmp/`, the fake logs, and `env.json` are excluded: the verifier creates
        and removes scratch trees under `tmp/` on every run.
        """
        entries: dict[str, Entry] = {}
        for name in SNAPSHOT_ROOTS:
            base = self.root / name
            if not base.is_dir():
                continue
            for directory, subdirs, files in os.walk(base):
                subdirs.sort()
                for child in sorted(subdirs) + sorted(files):
                    full = Path(directory) / child
                    entries[full.relative_to(self.root).as_posix()] = _entry_for(
                        full
                    )
        return entries

    def assert_unchanged(
        self, before: Mapping[str, Entry], *, within: str = ""
    ) -> None:
        """Fail when any sandbox entry was created, removed, or altered."""
        after = self.snapshot()
        if within:
            before = {
                key: value
                for key, value in before.items()
                if key == within or key.startswith(within.rstrip("/") + "/")
            }
            after = {
                key: value
                for key, value in after.items()
                if key == within or key.startswith(within.rstrip("/") + "/")
            }
        changes: list[str] = []
        for key in sorted(set(before) | set(after)):
            if key not in after:
                changes.append(f"removed  {key}")
            elif key not in before:
                changes.append(f"added    {key}")
            else:
                fields = before[key].differences(after[key])
                if fields:
                    changes.append(f"changed  {key} ({', '.join(fields)})")
        if not changes:
            return
        shown = changes[:MAX_REPORTED_CHANGES]
        if len(changes) > len(shown):
            shown.append(f"... and {len(changes) - len(shown)} more")
        raise AssertionError(
            f"sandbox {self.root} changed: {len(changes)} path(s)\n"
            + "\n".join(f"  {line}" for line in shown)
        )

    # -- teardown -------------------------------------------------------

    def close(self, keep: bool = False) -> None:
        """Remove the sandbox, or keep it and print where it is.

        Removing requires the ownership marker `create()` writes: a root that
        lost it is left alone and reported, never deleted.
        """
        if keep:
            print(f"kept sandbox: {self.root}", file=sys.stderr)
            return
        if not self.root.exists():
            return
        if not (self.root / SANDBOX_MARKER).is_file():
            raise HarnessError(
                f"refusing to remove {self.root}: no {SANDBOX_MARKER} marker"
            )
        shutil.rmtree(self.root, ignore_errors=True)


class SandboxTestCase(unittest.TestCase):
    """Base for the cases: one sandbox per test, kept only on a kept failure."""

    def sandbox(
        self,
        fakes: Sequence[str] = DEFAULT_FAKES,
        env: Mapping[str, str] | None = None,
    ) -> Sandbox:
        """Create a sandbox and register its removal with this test."""
        sandbox = Sandbox.create(fakes=fakes, env=env)
        self.addCleanup(self._close_sandbox, sandbox)
        return sandbox

    def _close_sandbox(self, sandbox: Sandbox) -> None:
        sandbox.close(keep=_keep_failed_sandbox(self))

    def assertExit(self, result: RunResult, expected: int) -> None:  # noqa: N802
        """Assert an exit status, with the command and both streams on failure."""
        self.assertEqual(result.returncode, expected, result.describe())

    def assertInResult(self, needle: str, result: RunResult) -> None:  # noqa: N802
        """Assert a substring of either stream; use the stream-specific forms."""
        self.assertIn(needle, result.stdout + result.stderr, result.describe())

    def assertOnStdout(self, needle: str, result: RunResult) -> None:  # noqa: N802
        """Assert a substring of stdout, with the command and both streams."""
        self.assertIn(needle, result.stdout, result.describe())

    def assertOnStderr(self, needle: str, result: RunResult) -> None:  # noqa: N802
        """Assert a substring of stderr, with the command and both streams."""
        self.assertIn(needle, result.stderr, result.describe())

    def assertExists(  # noqa: N802
        self, sandbox: Sandbox, relpath: str, result: RunResult
    ) -> None:
        """Assert a sandbox path exists, with the command and both streams."""
        self.assertTrue(sandbox.exists(relpath), f"{relpath}\n{result.describe()}")

    def assertMissing(  # noqa: N802
        self, sandbox: Sandbox, relpath: str, result: RunResult
    ) -> None:
        """Assert a sandbox path is absent, with the command and both streams."""
        self.assertFalse(sandbox.exists(relpath), f"{relpath}\n{result.describe()}")


def _keep_failed_sandbox(case: unittest.TestCase) -> bool:
    """True when KEEP_SANDBOX=1 is set and the case has already failed."""
    if os.environ.get(KEEP_SANDBOX_VAR) != "1":
        return False
    outcome = getattr(case, "_outcome", None)
    if outcome is None:
        return True
    if not getattr(outcome, "success", True):
        return True
    result = getattr(outcome, "result", None)
    if result is None:
        return False
    for test, _text in list(result.failures) + list(result.errors):
        owner = getattr(test, "test_case", test)
        if owner is case:
            return True
    return False
