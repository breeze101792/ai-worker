"""Cases A — harness self-tests and clean baseline (T-0001…T-0009)."""

from __future__ import annotations

import contextlib
import io
import os
from pathlib import Path

from tests import harness

GROUP_ORDER = ("core", "web", "nas", "all")
EXCLUDED_ROOTS = (".git", ".claude", ".codex", ".omx", ".ui-state", "docs", "tests")
NESTED_DOCS = "repo/codex/skills/docs"
PROBE = ["bash", "-c", "echo o; echo e >&2; exit 3"]
MAPPED_ARGV = ["bash", "setup.sh", "help"]
PROBE_MODE = 0o600
PROBE_MTIME = 1_000_000
CHANGED_BYTE = "repo/README.md"
CHANGED_MODE = "repo/setup.sh"
CHANGED_MTIME = "repo/CLAUDE.md"
ADDED_PATH = "repo/added.txt"
REMOVED_PATH = "repo/Models.md"
CLOSED_ENV_KEYS = frozenset(
    {
        "HOME",
        "PATH",
        "TMPDIR",
        "PYTHONDONTWRITEBYTECODE",
        "TERM",
        "NO_COLOR",
        "LC_ALL",
    }
)
INHERITED_NAMES = (
    "HOST_PROFILE",
    "SKILL_GROUP",
    "XDG_CONFIG_HOME",
    "XDG_DATA_HOME",
    "XDG_CACHE_HOME",
    "XDG_STATE_HOME",
    "OPENCODE_CONFIG_DIR",
)
SANCTION_BINARY = "/bin/sh"
NOT_UNDER_SANDBOX = "is not under the sandbox"


def parse_groups(stdout: str) -> list[tuple[str, int, list[str]]]:
    """Read `list-groups` output into (name, count, members) rows."""
    rows = []
    for line in stdout.splitlines():
        if not line.strip():
            continue
        parts = line.split(None, 2)
        rows.append((parts[0], int(parts[1]), parts[2].split()))
    return rows


class HarnessCases(harness.SandboxTestCase):
    def test_t0001_setup_sync_reports_no_drift(self) -> None:
        """T-0001: a pristine copy has no drift; `setup sync` exits 0."""
        sandbox = self.sandbox()
        result = sandbox.run(["setup", "sync"])
        self.assertExit(result, 0)
        self.assertNotIn("drift", result.stdout, result.describe())

    def test_t0002_sync_audit_is_clean(self) -> None:
        """T-0002: `sync audit` exits 0 on the pristine copy."""
        sandbox = self.sandbox()
        result = sandbox.run(["sync", "audit"])
        self.assertExit(result, 0)
        self.assertOnStdout(
            "carries only its own tool's keys and no model", result
        )

    def test_t0003_list_groups_counts_and_order(self) -> None:
        """T-0003: `setup list-groups` prints group counts and members in order."""
        sandbox = self.sandbox()
        result = sandbox.run(["setup", "list-groups"])
        self.assertExit(result, 0)
        rows = parse_groups(result.stdout)
        self.assertEqual(
            [row[0] for row in rows], list(GROUP_ORDER), result.describe()
        )
        counts = {name: count for name, count, _ in rows}
        members = {name: names for name, _, names in rows}
        self.assertEqual(counts["core"], 9, result.describe())
        self.assertEqual(counts["web"], 2, result.describe())
        self.assertEqual(counts["nas"], 1, result.describe())
        self.assertEqual(counts["all"], 12, result.describe())
        self.assertEqual(
            members["all"],
            members["core"] + members["web"] + members["nas"],
            result.describe(),
        )
        for name in GROUP_ORDER:
            self.assertEqual(
                counts[name], len(members[name]), result.describe()
            )

    def test_t0004_copy_excludes_root_only(self) -> None:
        """T-0004: the copy drops the root exclusions and keeps nested `docs`."""
        sandbox = self.sandbox()
        keys = sandbox.snapshot()
        self.assertIn(NESTED_DOCS, keys)
        for name in EXCLUDED_ROOTS:
            excluded = f"repo/{name}"
            found = [
                key
                for key in keys
                if key == excluded or key.startswith(excluded + "/")
            ]
            self.assertEqual(found, [], f"{excluded} was copied")
        caches = [key for key in keys if "__pycache__" in key.split("/")]
        self.assertEqual(caches, [])
        self.assertIn("repo/setup.sh", keys)
        self.assertIn("repo/scripts/render-configs.py", keys)
        self.assertIn("repo/scripts/sync-agents.py", keys)
        # A remembered UI selection at the repo root is dropped; a nested one
        # of the same name is copied (T-0004, REQ-TEST-022).
        self.assertEqual(
            harness._copy_ignore(
                str(harness.REPO_ROOT), [".ui-state", "setup.sh", "codex"]
            ),
            {".ui-state"},
        )
        self.assertEqual(
            harness._copy_ignore(
                str(harness.REPO_ROOT / "codex"), [".ui-state", "docs"]
            ),
            set(),
        )

    def test_t0005_guard_rejects_home_outside_the_sandbox(self) -> None:
        """T-0005: HOME outside the sandbox is refused before the run."""
        sandbox = self.sandbox(env={"HOME": str(Path.home())})
        with self.assertRaises(harness.HarnessError) as caught:
            sandbox.run(["setup", "help"])
        self.assertIn(NOT_UNDER_SANDBOX, str(caught.exception))
        self.assertIn(str(sandbox.root), str(caught.exception))

    def test_t0006_guard_rejects_host_path_and_escaping_paths(self) -> None:
        """T-0006: a host PATH entry, an escaping path, and an unsanctioned binary."""
        sandbox = self.sandbox()
        hostile = sandbox.env()["PATH"] + os.pathsep + "/usr/bin"
        with self.assertRaises(harness.HarnessError):
            sandbox.run(["setup", "help"], env={"PATH": hostile})
        for relpath in ("../x", "../../etc/passwd"):
            with self.assertRaises(harness.HarnessError):
                sandbox.read_text(relpath)
            with self.assertRaises(harness.HarnessError):
                sandbox.write_text(relpath, "nope")
        with self.assertRaises(harness.HarnessError):
            sandbox.path("../../etc/passwd")

        environment = sandbox.env()
        self.assertEqual(set(environment), set(CLOSED_ENV_KEYS))
        for name in INHERITED_NAMES:
            self.assertNotIn(name, environment)
        self.assertEqual(environment["TERM"], "dumb")
        self.assertEqual(environment["NO_COLOR"], "1")
        self.assertEqual(environment["PYTHONDONTWRITEBYTECODE"], "1")
        self.assertIn(environment["LC_ALL"], harness.LOCALE_CANDIDATES)

        if os.environ.get(harness.REAL_VERIFY_VAR) != harness.REAL_VERIFY_ENABLE:
            with self.assertRaises(harness.HarnessError):
                sandbox.sanction_host_fake("opencode", SANCTION_BINARY)

    def test_t0007_snapshot_detects_every_kind_of_change(self) -> None:
        """T-0007: snapshot sees a byte, a mode, an mtime, an add, and a remove."""
        sandbox = self.sandbox()
        before = sandbox.snapshot()
        sandbox.assert_unchanged(before)

        readme = sandbox.read_text(CHANGED_BYTE)
        sandbox.write_text(CHANGED_BYTE, "%" + readme[1:])
        sandbox.chmod(CHANGED_MODE, PROBE_MODE)
        sandbox.set_mtime(CHANGED_MTIME, PROBE_MTIME)
        sandbox.write_text(ADDED_PATH, "added\n")
        sandbox.remove(REMOVED_PATH)

        with self.assertRaises(AssertionError) as caught:
            sandbox.assert_unchanged(before)
        message = str(caught.exception)
        for expected in (
            CHANGED_BYTE,
            CHANGED_MODE,
            CHANGED_MTIME,
            ADDED_PATH,
            REMOVED_PATH,
        ):
            self.assertIn(expected, message)
        self.assertIn(str(sandbox.root), message)

    def test_t0008_run_captures_exit_code_and_streams(self) -> None:
        """T-0008: run() reports the exit status, both streams, and the argv."""
        sandbox = self.sandbox()
        result = sandbox.run(PROBE)
        self.assertExit(result, 3)
        self.assertEqual(result.stdout, "o\n", result.describe())
        self.assertEqual(result.stderr, "e\n", result.describe())
        self.assertEqual(result.cwd, sandbox.path("repo"), result.describe())
        self.assertEqual(result.argv, PROBE, result.describe())

        mapped = sandbox.run(["setup", "help"])
        self.assertEqual(mapped.argv, MAPPED_ARGV, mapped.describe())
        self.assertIn(f"command: {MAPPED_ARGV}", mapped.describe())

    def test_t0009_close_proves_ownership(self) -> None:
        """T-0009: close() removes only a sandbox carrying its own marker."""
        removed = self.sandbox()
        root = removed.root
        removed.close()
        self.assertFalse(root.exists())
        removed.close()

        kept = self.sandbox()
        stream = io.StringIO()
        with contextlib.redirect_stderr(stream):
            kept.close(keep=True)
        self.assertTrue(kept.root.is_dir())
        self.assertIn(str(kept.root), stream.getvalue())

        unowned = self.sandbox()
        unowned.remove(harness.SANDBOX_MARKER)
        with self.assertRaises(harness.HarnessError):
            unowned.close()
        self.assertTrue(unowned.root.is_dir())
        unowned.write_text(harness.SANDBOX_MARKER, harness.SANDBOX_MARKER_TEXT)
