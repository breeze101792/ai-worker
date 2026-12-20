"""Cases F — sync (T-0100…T-0121)."""

from __future__ import annotations

import re

from tests import fixtures, harness

SOURCE = "repo/opencode/agents/code-reviewer.md"
CLAUDE_MIRROR = "repo/claude/agents/code-reviewer.md"
CODEX_MIRROR = "repo/codex/agents/code-reviewer.toml"
SOURCE_DIR = "repo/opencode/agents"
HOSTS_DIR = "repo/hosts"
BROKEN_PROFILE = "repo/hosts/broken.jsonc"
BROKEN_PROFILE_BODY = '{\n  "pull": [\n'
AGENT = "code-reviewer"
NO_MIRROR_AGENTS = ("build", "design", "plan")
DRIFT_LINE = "\nA hand edit that the other copy does not carry.\n"
CODEX_DRIFT_LINE = "A hand edit that the other copy does not carry."
FOREIGN_KEY = "mode: primary"
MODEL_KEY_LINE = 'model = "x"\n'
HOST_MODEL = "glm-5.3:cloud"
LEAK_TEXT = "`task` tool"
FENCE = "---"
CODEX_OPEN = 'developer_instructions = """'
CODEX_CLOSE = '"""'
CLAUDE_TOOLS_PREFIX = "tools:"
CODEX_NAME_PREFIX = "name ="
MIRROR_COLUMNS = 2
AGENT_COLUMN_GAP = r"\s{2,}"


def markdown_body(text: str) -> str:
    """The text after the closing frontmatter fence, as the sync reads it."""
    lines = text.split("\n")
    close = lines.index(FENCE, 1)
    return "\n".join(lines[close + 1 :]).strip("\n")


def drift_markdown(sandbox: harness.Sandbox, path: str) -> None:
    """Append a line to a markdown mirror body, without touching frontmatter."""
    sandbox.append_text(path, DRIFT_LINE)


def drift_codex(sandbox: harness.Sandbox, path: str) -> None:
    """Append a line inside the codex TOML body block."""
    text = sandbox.read_text(path)
    index = text.rfind(CODEX_CLOSE)
    sandbox.write_text(path, text[:index] + CODEX_DRIFT_LINE + "\n" + text[index:])


def insert_after(sandbox: harness.Sandbox, path: str, anchor: str, line: str) -> None:
    """Insert one line directly after the first line that starts with `anchor`."""
    lines = sandbox.read_text(path).split("\n")
    index = next(i for i, text in enumerate(lines) if text.startswith(anchor))
    lines.insert(index + 1, line)
    sandbox.write_text(path, "\n".join(lines))


def add_foreign_key_to_claude_mirror(sandbox: harness.Sandbox) -> None:
    insert_after(sandbox, CLAUDE_MIRROR, "name:", FOREIGN_KEY)


def list_rows(stdout: str) -> list[tuple[str, list[str]]]:
    """Parse `sync list` output into (agent, cells) rows, skipping the header."""
    rows = []
    for line in stdout.splitlines()[1:]:
        if not line.strip():
            continue
        parts = re.split(AGENT_COLUMN_GAP, line.strip())
        rows.append((parts[0], parts[1:]))
    return rows


class SyncCases(harness.SandboxTestCase):
    def test_t0100_list_reports_every_agent(self) -> None:
        """T-0100: `sync list` shows one row per source agent and its mirror state."""
        sandbox = self.sandbox()
        before = sandbox.snapshot()
        result = sandbox.run(["sync", "list"])
        self.assertExit(result, 0)
        sources = sorted(
            key.rsplit("/", 1)[1][: -len(".md")]
            for key, entry in before.items()
            if key.startswith(SOURCE_DIR + "/") and entry.kind == "file"
        )
        self.assertTrue(sources, "the copy carries no opencode agent")
        rows = list_rows(result.stdout)
        self.assertEqual(
            [name for name, _ in rows], sources, result.describe()
        )
        for name, cells in rows:
            self.assertEqual(
                len(cells), MIRROR_COLUMNS, f"{name}: {cells}\n{result.describe()}"
            )
            missing = name in NO_MIRROR_AGENTS
            expected = ["missing", "missing"] if missing else ["ok", "ok"]
            self.assertEqual(cells, expected, f"{name}\n{result.describe()}")
        sandbox.assert_unchanged(before)

    def test_t0101_drift_is_reported_by_both_front_ends(self) -> None:
        """T-0101: `setup sync` and `sync check` both exit 1 on a drifted mirror."""
        sandbox = self.sandbox()
        drift_markdown(sandbox, CLAUDE_MIRROR)
        through_setup = sandbox.run(["setup", "sync"])
        self.assertExit(through_setup, 1)
        self.assertOnStdout(AGENT, through_setup)
        self.assertOnStdout("claude", through_setup)
        self.assertOnStdout("body", through_setup)
        direct = sandbox.run(["sync", "check", AGENT])
        self.assertExit(direct, 1)
        self.assertOnStdout("drift", direct)
        self.assertOnStdout(AGENT, direct)
        self.assertOnStdout("body", direct)

    def test_t0102_apply_dry_run_shows_the_diff_and_writes_nothing(self) -> None:
        """T-0102: `apply --dry-run` prints a diff, exits 0, writes nothing."""
        sandbox = self.sandbox()
        drift_markdown(sandbox, CLAUDE_MIRROR)
        before = sandbox.snapshot()
        result = sandbox.run(["sync", "apply", AGENT, "--dry-run"])
        self.assertExit(result, 0)
        self.assertOnStdout("update", result)
        self.assertOnStdout("---", result)
        sandbox.assert_unchanged(before)

    def test_t0103_apply_updates_the_mirror_and_audits_clean(self) -> None:
        """T-0103: `apply` copies the body and the run ends clean."""
        sandbox = self.sandbox()
        drift_markdown(sandbox, CLAUDE_MIRROR)
        source_body = markdown_body(sandbox.read_text(SOURCE))
        result = sandbox.run(["sync", "apply", AGENT])
        self.assertExit(result, 0)
        self.assertOnStdout("clean", result)
        self.assertEqual(
            markdown_body(sandbox.read_text(CLAUDE_MIRROR)),
            source_body,
            result.describe(),
        )

    def test_t0104_tool_flag_limits_apply_to_one_mirror(self) -> None:
        """T-0104: `apply --tool claude` fixes the claude mirror and leaves codex."""
        sandbox = self.sandbox()
        drift_markdown(sandbox, CLAUDE_MIRROR)
        drift_codex(sandbox, CODEX_MIRROR)
        source_body = markdown_body(sandbox.read_text(SOURCE))
        result = sandbox.run(["sync", "apply", AGENT, "--tool", "claude"])
        self.assertExit(result, 0)
        self.assertEqual(
            markdown_body(sandbox.read_text(CLAUDE_MIRROR)),
            source_body,
            result.describe(),
        )
        self.assertIn(
            CODEX_DRIFT_LINE, sandbox.read_text(CODEX_MIRROR), result.describe()
        )
        still = sandbox.run(["sync", "check", AGENT, "--tool", "codex"])
        self.assertExit(still, 1)

    def test_t0105_apply_all_warns_and_succeeds(self) -> None:
        """T-0105: `apply --all` rewrites every mirror, warns, and exits 0."""
        sandbox = self.sandbox()
        drift_markdown(sandbox, CLAUDE_MIRROR)
        result = sandbox.run(["sync", "apply", "--all"])
        self.assertExit(result, 0)
        self.assertOnStdout("warning", result)
        self.assertOnStdout("--all", result)

    def test_t0106_apply_needs_an_agent(self) -> None:
        """T-0106: `apply` with no agent and no `--all` is a usage error."""
        result = self.sandbox().run(["sync", "apply"])
        self.assertExit(result, 2)
        self.assertOnStderr("name at least one agent", result)

    def test_t0107_unknown_agent_is_a_usage_error(self) -> None:
        """T-0107: `apply bogus` names an agent that does not exist."""
        result = self.sandbox().run(["sync", "apply", "bogus"])
        self.assertExit(result, 2)
        self.assertOnStderr("unknown agent", result)

    def test_t0108_tool_flag_must_follow_the_action(self) -> None:
        """T-0108: `--tool` before the action word is an argparse usage error."""
        result = self.sandbox().run(["sync", "--tool", "claude", "check"])
        self.assertExit(result, 2)

    def test_t0109_check_ignores_the_unselected_mirror(self) -> None:
        """T-0109: `check --tool codex` exits 0 while the claude mirror drifts."""
        sandbox = self.sandbox()
        drift_markdown(sandbox, CLAUDE_MIRROR)
        result = sandbox.run(["sync", "check", AGENT, "--tool", "codex"])
        self.assertExit(result, 0)

    def test_t0110_a_foreign_frontmatter_key_fails_audit_and_check(self) -> None:
        """T-0110: `mode` in a Claude mirror is a hard audit finding."""
        sandbox = self.sandbox()
        add_foreign_key_to_claude_mirror(sandbox)
        audited = sandbox.run(["sync", "audit"])
        self.assertExit(audited, 1)
        self.assertOnStdout("foreign key: `mode`", audited)
        checked = sandbox.run(["setup", "sync"])
        self.assertExit(checked, 1)
        self.assertOnStdout("foreign key: `mode`", checked)

    def test_t0111_a_model_key_fails_audit(self) -> None:
        """T-0111: a top-level `model` key in a mirror is a hard finding."""
        sandbox = self.sandbox()
        sandbox.append_text(CODEX_MIRROR, "\n" + MODEL_KEY_LINE)
        result = sandbox.run(["sync", "audit"])
        self.assertExit(result, 1)
        self.assertOnStdout("`model` key", result)

    def test_t0112_a_host_model_id_fails_audit(self) -> None:
        """T-0112: a model ID a host profile names is a hard finding."""
        sandbox = self.sandbox()
        sandbox.append_text(SOURCE, f"\nModel note: {HOST_MODEL} is available.\n")
        result = sandbox.run(["sync", "audit"])
        self.assertExit(result, 1)
        self.assertOnStdout(f"model: {HOST_MODEL} is a host model ID", result)

    def test_t0113_a_tool_specific_phrase_only_warns(self) -> None:
        """T-0113: another tool's mechanism named in a body is advisory."""
        sandbox = self.sandbox()
        text = sandbox.read_text(CODEX_MIRROR)
        head, _, tail = text.partition(CODEX_OPEN)
        sandbox.write_text(CODEX_MIRROR, f"{head}{CODEX_OPEN}\n{LEAK_TEXT}\n{tail}")
        result = sandbox.run(["sync", "audit"])
        self.assertExit(result, 0)
        warnings = [
            line for line in result.stdout.splitlines() if line.startswith("warn")
        ]
        self.assertTrue(warnings, result.describe())
        self.assertTrue(
            any("codex" in line for line in warnings), result.describe()
        )
        self.assertOnStdout("tool-specific", result)

    def test_t0114_an_unloadable_profile_fails_the_audit(self) -> None:
        """T-0114: a host profile that will not parse exits 2 naming the file."""
        sandbox = self.sandbox()
        sandbox.write_text(BROKEN_PROFILE, BROKEN_PROFILE_BODY)
        result = sandbox.run(["sync", "audit"])
        self.assertExit(result, 2)
        self.assertOnStderr("broken.jsonc", result)

    def test_t0115_no_host_profiles_fails_the_audit(self) -> None:
        """T-0115: with no `hosts/` directory the audit cannot run."""
        sandbox = self.sandbox()
        sandbox.remove(HOSTS_DIR)
        result = sandbox.run(["sync", "audit"])
        self.assertExit(result, 2)
        self.assertOnStderr("no host profiles to audit against", result)

    def test_t0116_apply_keeps_the_other_frontmatter_values(self) -> None:
        """T-0116: `apply` copies body and description only, never other keys."""
        sandbox = self.sandbox()
        claude_tools = next(
            line
            for line in sandbox.read_text(CLAUDE_MIRROR).splitlines()
            if line.startswith(CLAUDE_TOOLS_PREFIX)
        )
        codex_name = next(
            line
            for line in sandbox.read_text(CODEX_MIRROR).splitlines()
            if line.startswith(CODEX_NAME_PREFIX)
        )
        drift_markdown(sandbox, SOURCE)
        result = sandbox.run(["sync", "apply", AGENT])
        self.assertExit(result, 0)
        claude_after = sandbox.read_text(CLAUDE_MIRROR)
        self.assertIn(CODEX_DRIFT_LINE, claude_after, result.describe())
        self.assertIn(claude_tools, claude_after, result.describe())
        codex_after = sandbox.read_text(CODEX_MIRROR)
        self.assertIn(CODEX_DRIFT_LINE, codex_after, result.describe())
        self.assertIn(codex_name, codex_after, result.describe())

    def test_t0117_check_tool_claude_ignores_a_codex_drift(self) -> None:
        """T-0117: `check --tool claude` exits 0 while the codex mirror drifts."""
        sandbox = self.sandbox()
        drift_codex(sandbox, CODEX_MIRROR)
        result = sandbox.run(["sync", "check", "--tool", "claude"])
        self.assertExit(result, 0)

    def test_t0118_missing_sync_helper(self) -> None:
        """T-0118: a missing sync helper exits 1 and names it."""
        sandbox = self.sandbox()
        sandbox.remove(fixtures.SYNC_HELPER)
        result = sandbox.run(["setup", "sync"])
        self.assertExit(result, 1)
        self.assertOnStderr("Sync helper not found", result)

    def test_t0119_both_dry_run_rewrites_write_nothing(self) -> None:
        """T-0119: both `sync --dry-run apply` forms write nothing and exit 0."""
        after_token = self.sandbox()
        drift_markdown(after_token, CLAUDE_MIRROR)
        before = after_token.snapshot()
        first = after_token.run(["setup", "sync", "--dry-run", "apply", AGENT])
        self.assertExit(first, 0)
        self.assertOnStdout("update", first)
        after_token.assert_unchanged(before)

        before_token = self.sandbox()
        drift_markdown(before_token, CLAUDE_MIRROR)
        before = before_token.snapshot()
        second = before_token.run(["setup", "--dry-run", "sync", "apply", AGENT])
        self.assertExit(second, 0)
        self.assertOnStdout("update", second)
        before_token.assert_unchanged(before)

    def test_t0120_post_apply_audit_failure_still_updates_the_body(self) -> None:
        """T-0120: a foreign key left in the mirror fails the run after the write."""
        sandbox = self.sandbox()
        add_foreign_key_to_claude_mirror(sandbox)
        drift_markdown(sandbox, CLAUDE_MIRROR)
        source_body = markdown_body(sandbox.read_text(SOURCE))
        result = sandbox.run(["setup", "sync", "apply", AGENT])
        self.assertExit(result, 1)
        self.assertOnStdout("foreign key: `mode`", result)
        self.assertEqual(
            markdown_body(sandbox.read_text(CLAUDE_MIRROR)),
            source_body,
            result.describe(),
        )

    def test_t0121_post_apply_dry_run_skips_the_audit(self) -> None:
        """T-0121: `apply --dry-run` exits 0 and never audits."""
        sandbox = self.sandbox()
        add_foreign_key_to_claude_mirror(sandbox)
        drift_markdown(sandbox, CLAUDE_MIRROR)
        before = sandbox.snapshot()
        result = sandbox.run(["setup", "sync", "apply", AGENT, "--dry-run"])
        self.assertExit(result, 0)
        self.assertNotIn(
            "audit of the named agents", result.stdout, result.describe()
        )
        sandbox.assert_unchanged(before)
