"""Cases G — all, and the opt-in real verify (T-0130…T-0132, T-0150)."""

from __future__ import annotations

import os
import shutil

from tests import fixtures, harness

REAL_AGENT = "opencode"
SKIP_MESSAGE = "set RUN_REAL_VERIFY=1 to run the real opencode binary"


class AllCases(harness.SandboxTestCase):
    def test_t0130_all_pulls_then_links(self) -> None:
        """T-0130: `all --host` pulls every model, then links and renders opencode."""
        sandbox = self.sandbox()
        expected = fixtures.pull_entries(
            sandbox.read_text(fixtures.NIXLAB_PROFILE)
        )
        self.assertTrue(expected, "the nixlab profile names no model")
        result = sandbox.run(
            ["setup", "all", "--host", "nixlab"],
            env={"FAKE_OLLAMA_LOG": str(sandbox.path(fixtures.OLLAMA_LOG))},
        )
        self.assertExit(result, 0)
        self.assertEqual(
            sandbox.read_text(fixtures.OLLAMA_LOG).splitlines(),
            [f"pull {model}" for model in expected],
            result.describe(),
        )
        self.assertExists(sandbox, fixtures.OPENCODE_AGENTSMD, result)
        self.assertExists(sandbox, fixtures.OPENCODE_TARGET, result)
        self.assertIn(
            "provider",
            sandbox.read_text(fixtures.OPENCODE_TARGET),
            result.describe(),
        )

    def test_t0131_all_dry_run_writes_nothing_and_pulls_nothing(self) -> None:
        """T-0131: `all --dry-run` runs no fake and leaves the tree identical."""
        sandbox = self.sandbox()
        before = sandbox.snapshot()
        result = sandbox.run(
            ["setup", "all", "--host", "nixlab", "--dry-run"],
            env={"FAKE_OLLAMA_LOG": str(sandbox.path(fixtures.OLLAMA_LOG))},
        )
        self.assertExit(result, 0)
        self.assertMissing(sandbox, fixtures.OLLAMA_LOG, result)
        sandbox.assert_unchanged(before)

    def test_t0132_all_without_a_host_links_only(self) -> None:
        """T-0132: `all` with no host profile pulls nothing and links opencode."""
        sandbox = self.sandbox()
        result = sandbox.run(
            ["setup", "all"],
            env={"FAKE_OLLAMA_LOG": str(sandbox.path(fixtures.OLLAMA_LOG))},
        )
        self.assertExit(result, 0)
        self.assertMissing(sandbox, fixtures.OLLAMA_LOG, result)
        self.assertExists(sandbox, fixtures.OPENCODE_AGENTSMD, result)
        self.assertExists(sandbox, fixtures.OPENCODE_TARGET, result)


class RealVerifyCases(harness.SandboxTestCase):
    def test_t0150_the_real_binary_accepts_the_composed_config(self) -> None:
        """T-0150: opt-in; the real `opencode` loads the composed config."""
        if os.environ.get(harness.REAL_VERIFY_VAR) != harness.REAL_VERIFY_ENABLE:
            self.skipTest(SKIP_MESSAGE)
        binary = shutil.which(REAL_AGENT)
        if binary is None:
            self.skipTest(f"{SKIP_MESSAGE}; no {REAL_AGENT} on PATH")

        sandbox = self.sandbox(fakes=("ollama",))
        sandbox.sanction_host_fake(REAL_AGENT, binary)
        before = sandbox.snapshot()
        result = sandbox.run(["render", "--host", "nixlab", "--verify"])
        self.assertExit(result, 0)
        self.assertOnStdout("verified", result)
        sandbox.assert_unchanged(before)
