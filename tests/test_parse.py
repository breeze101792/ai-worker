"""Cases B — argument parsing and host/group selection (T-0010…T-0024)."""

from __future__ import annotations

from tests import fixtures, harness


class ParseCases(harness.SandboxTestCase):
    def test_t0010_unknown_argument(self) -> None:
        """T-0010: an unknown word is a usage error."""
        result = self.sandbox().run(["setup", "bogus"])
        self.assertExit(result, 1)
        self.assertOnStderr("Unknown argument", result)

    def test_t0011_check_only_with_render(self) -> None:
        """T-0011: `--check` on `link` is refused."""
        result = self.sandbox().run(["setup", "link", "--check"])
        self.assertExit(result, 1)
        self.assertOnStderr("--check is only valid with render", result)

    def test_t0012_second_host_flag_is_an_error(self) -> None:
        """T-0012: a second `--host` is refused."""
        result = self.sandbox().run(
            ["setup", "render", "--host", "nixlab", "--host", "ollama"]
        )
        self.assertExit(result, 1)
        self.assertOnStderr("extra --host", result)

    def test_t0013_host_flag_needs_a_value(self) -> None:
        """T-0013: `--host` with no value is refused."""
        result = self.sandbox().run(["setup", "render", "--host"])
        self.assertExit(result, 1)
        self.assertOnStderr("--host needs a value", result)

    def test_t0014_group_flag_errors(self) -> None:
        """T-0014: a second `--group`, and `--group` with no value, are refused."""
        sandbox = self.sandbox()
        twice = sandbox.run(["setup", "link", "--group", "core", "--group", "web"])
        self.assertExit(twice, 1)
        self.assertOnStderr("extra --group", twice)
        empty = sandbox.run(["setup", "link", "--group"])
        self.assertExit(empty, 1)
        self.assertOnStderr("--group needs a value", empty)

    def test_t0015_unknown_host_names_the_profile(self) -> None:
        """T-0015: a missing host profile is a usage error naming its path."""
        result = self.sandbox().run(["setup", "render", "--host", "nope"])
        self.assertExit(result, 1)
        self.assertOnStderr("hosts/nope.jsonc", result)

    def test_t0016_host_equals_form_matches_spaced_form(self) -> None:
        """T-0016: `--host=N` and `--host N` install the same bytes."""
        spaced = self.sandbox()
        joined = self.sandbox()
        first = spaced.run(["setup", "render", "--host", "nixlab"])
        second = joined.run(["setup", "render", "--host=nixlab"])
        self.assertExit(first, 0)
        self.assertExit(second, 0)
        for target in fixtures.TARGETS:
            self.assertEqual(
                spaced.read_text(target),
                joined.read_text(target),
                f"{target}\n{first.describe()}",
            )

    def test_t0017_host_flag_beats_the_environment(self) -> None:
        """T-0017: `HOST_PROFILE` selects the host and `--host` overrides it."""
        sandbox = self.sandbox(env={"HOST_PROFILE": "nixlab"})
        from_env = sandbox.run(["setup", "render"])
        self.assertExit(from_env, 0)
        installed = sandbox.read_text(fixtures.OPENCODE_TARGET)
        self.assertIn("macllama", installed, from_env.describe())
        self.assertNotIn("ollama-local", installed, from_env.describe())

        from_flag = sandbox.run(["setup", "render", "--host", "ollama"])
        self.assertExit(from_flag, 0)
        replaced = sandbox.read_text(fixtures.OPENCODE_TARGET)
        self.assertIn("ollama-local", replaced, from_flag.describe())
        self.assertNotIn("macllama", replaced, from_flag.describe())

    def test_t0018_skill_group_env_and_flag(self) -> None:
        """T-0018: `SKILL_GROUP` selects the group, and `--group` overrides it."""
        from_env = self.sandbox(env={"SKILL_GROUP": "web"})
        result = from_env.run(["setup", "link"])
        self.assertExit(result, 0)
        self.assertExists(
            from_env, f"{fixtures.OPENCODE_SKILLS}/webapp-design", result
        )
        self.assertMissing(
            from_env, f"{fixtures.OPENCODE_SKILLS}/project-design", result
        )
        self.assertExists(
            from_env, f"{fixtures.OPENCODE_COMMANDS}/webapp.md", result
        )
        self.assertMissing(
            from_env, f"{fixtures.OPENCODE_COMMANDS}/design.md", result
        )

        from_flag = self.sandbox()
        result = from_flag.run(["setup", "link", "--group", "core"])
        self.assertExit(result, 0)
        self.assertExists(
            from_flag, f"{fixtures.OPENCODE_SKILLS}/project-design", result
        )
        self.assertMissing(
            from_flag, f"{fixtures.OPENCODE_SKILLS}/webapp-design", result
        )
        self.assertExists(
            from_flag, f"{fixtures.OPENCODE_COMMANDS}/design.md", result
        )
        self.assertMissing(
            from_flag, f"{fixtures.OPENCODE_COMMANDS}/webapp.md", result
        )

    def test_t0019_help_writes_nothing(self) -> None:
        """T-0019: `setup help` prints usage and leaves the tree untouched."""
        sandbox = self.sandbox()
        before = sandbox.snapshot()
        result = sandbox.run(["setup", "help"])
        self.assertExit(result, 0)
        self.assertOnStdout("Usage:", result)
        self.assertOnStdout("list-groups", result)
        sandbox.assert_unchanged(before)

    def test_t0020_no_command_runs_all(self) -> None:
        """T-0020: a bare `setup` runs `all`: opencode linked and installed."""
        sandbox = self.sandbox()
        result = sandbox.run(["setup"])
        self.assertExit(result, 0)
        self.assertExists(sandbox, fixtures.OPENCODE_AGENTSMD, result)
        self.assertExists(sandbox, fixtures.OPENCODE_TARGET, result)
        self.assertMissing(sandbox, fixtures.CLAUDE_DIR, result)

    def test_t0021_unknown_tool(self) -> None:
        """T-0021: `link foo` names no known tool."""
        result = self.sandbox().run(["setup", "link", "foo"])
        self.assertExit(result, 1)
        self.assertOnStderr("Unknown tool", result)

    def test_t0022_host_ignored_by_list_groups_and_help(self) -> None:
        """T-0022: `list-groups` and `help` never resolve `--host`."""
        sandbox = self.sandbox()
        listed = sandbox.run(["setup", "list-groups", "--host", "nope"])
        self.assertExit(listed, 0)
        helped = sandbox.run(["setup", "help", "--host", "nope"])
        self.assertExit(helped, 0)

    def test_t0023_check_wins_over_dry_run(self) -> None:
        """T-0023: `--dry-run --check` reports drift, exits 1, writes nothing."""
        sandbox = self.sandbox()
        installed = sandbox.run(["setup", "render", "--host", "nixlab"])
        self.assertExit(installed, 0)
        sandbox.write_text(
            fixtures.OPENCODE_SOURCE,
            fixtures.drift_opencode_source(
                sandbox.read_text(fixtures.OPENCODE_SOURCE)
            ),
        )
        before = sandbox.snapshot()
        result = sandbox.run(
            ["setup", "render", "--host", "nixlab", "--dry-run", "--check"]
        )
        self.assertExit(result, 1)
        sandbox.assert_unchanged(before)

    def test_t0024_sync_rejects_a_setup_only_flag(self) -> None:
        """T-0024: everything after `sync` goes to the helper, which rejects it."""
        result = self.sandbox().run(["setup", "sync", "--host", "nope"])
        self.assertExit(result, 2)
