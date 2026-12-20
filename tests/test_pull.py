"""Cases C — pull (T-0030…T-0037)."""

from __future__ import annotations

from tests import fixtures, harness

EMPTY_PROFILE = "repo/hosts/empty.jsonc"
BAD_PROFILE = "repo/hosts/bad.jsonc"
BAD_PROFILE_BODY = '{\n  "bogus": 1\n}\n'
FAIL_STATUS = 7


def nixlab_models(sandbox: harness.Sandbox) -> list[str]:
    """The `pull` list of the checked-in nixlab profile, in order."""
    return fixtures.pull_entries(sandbox.read_text(fixtures.NIXLAB_PROFILE))


class PullCases(harness.SandboxTestCase):
    def test_t0030_pull_calls_the_fake_once_per_model(self) -> None:
        """T-0030: `pull --host` records one `pull <model>` line per model, in order."""
        sandbox = self.sandbox(fakes=("ollama",))
        expected = nixlab_models(sandbox)
        self.assertTrue(expected, "the nixlab profile names no model")
        result = sandbox.run(
            ["setup", "pull", "--host", "nixlab"],
            env={"FAKE_OLLAMA_LOG": str(sandbox.path(fixtures.OLLAMA_LOG))},
        )
        self.assertExit(result, 0)
        self.assertEqual(
            sandbox.read_text(fixtures.OLLAMA_LOG).splitlines(),
            [f"pull {model}" for model in expected],
            result.describe(),
        )
        for target in fixtures.TARGETS:
            self.assertMissing(sandbox, target, result)

    def test_t0031_pull_without_a_host_pulls_nothing(self) -> None:
        """T-0031: `pull` with no host profile reports nothing to pull."""
        sandbox = self.sandbox(fakes=("ollama",))
        result = sandbox.run(
            ["setup", "pull"],
            env={"FAKE_OLLAMA_LOG": str(sandbox.path(fixtures.OLLAMA_LOG))},
        )
        self.assertExit(result, 0)
        self.assertOnStdout("nothing to pull", result)
        self.assertMissing(sandbox, fixtures.OLLAMA_LOG, result)

    def test_t0032_pull_dry_run_lists_models_and_writes_nothing(self) -> None:
        """T-0032: `pull --dry-run` lists each model and calls no fake."""
        sandbox = self.sandbox(fakes=("ollama",))
        expected = nixlab_models(sandbox)
        self.assertTrue(expected, "the nixlab profile names no model")
        before = sandbox.snapshot()
        result = sandbox.run(
            ["setup", "pull", "--host", "nixlab", "--dry-run"],
            env={"FAKE_OLLAMA_LOG": str(sandbox.path(fixtures.OLLAMA_LOG))},
        )
        self.assertExit(result, 0)
        for model in expected:
            self.assertOnStdout(f"Would pull: {model}", result)
        self.assertMissing(sandbox, fixtures.OLLAMA_LOG, result)
        sandbox.assert_unchanged(before)

    def test_t0033_pull_without_ollama_fails(self) -> None:
        """T-0033: no `ollama` on PATH is a usage error naming both."""
        sandbox = self.sandbox(fakes=("opencode",))
        result = sandbox.run(["setup", "pull", "--host", "nixlab"])
        self.assertExit(result, 1)
        self.assertOnStderr("ollama", result)
        self.assertOnStderr("PATH", result)

    def test_t0034_pull_with_an_empty_list_pulls_nothing(self) -> None:
        """T-0034: a profile with no `pull` list runs no fake."""
        sandbox = self.sandbox(fakes=("ollama",))
        sandbox.write_text(EMPTY_PROFILE, "{}\n")
        result = sandbox.run(
            ["setup", "pull", "--host", "empty"],
            env={"FAKE_OLLAMA_LOG": str(sandbox.path(fixtures.OLLAMA_LOG))},
        )
        self.assertExit(result, 0)
        self.assertMissing(sandbox, fixtures.OLLAMA_LOG, result)

    def test_t0035_failed_pull_propagates_the_tool_status(self) -> None:
        """T-0035: a failing `ollama pull` aborts `all` with the fake's status."""
        sandbox = self.sandbox(fakes=("ollama", "opencode"))
        result = sandbox.run(
            ["setup", "all", "--host", "nixlab"],
            env={"FAKE_OLLAMA_FAIL": str(FAIL_STATUS)},
        )
        self.assertExit(result, FAIL_STATUS)
        self.assertMissing(sandbox, fixtures.OPENCODE_TARGET, result)

    def test_t0036_unreadable_pull_entries(self) -> None:
        """T-0036: a profile the renderer rejects blocks the pull."""
        sandbox = self.sandbox(fakes=("ollama", "opencode"))
        sandbox.write_text(BAD_PROFILE, BAD_PROFILE_BODY)
        result = sandbox.run(["setup", "pull", "--host", "bad"])
        self.assertExit(result, 1)
        self.assertOnStderr("Cannot read the pull entries", result)

    def test_t0037_missing_renderer_blocks_pull_and_render(self) -> None:
        """T-0037: a missing render helper exits 1 for `pull` and for `render`."""
        sandbox = self.sandbox(fakes=("ollama", "opencode"))
        sandbox.remove(fixtures.RENDER_HELPER)
        pulled = sandbox.run(["setup", "pull", "--host", "nixlab"])
        self.assertExit(pulled, 1)
        self.assertOnStderr("Render helper not found", pulled)
        rendered = sandbox.run(["setup", "render"])
        self.assertExit(rendered, 1)
        self.assertOnStderr("Render helper not found", rendered)
