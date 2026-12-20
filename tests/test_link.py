"""Cases E — link and list-groups (T-0070…T-0082, T-0084…T-0096)."""

from __future__ import annotations

from tests import fixtures, harness

OPENCODE_DIR = fixtures.OPENCODE_DIR
OPENCODE_TARGET = fixtures.OPENCODE_TARGET
OPENCODE_AGENTSMD = fixtures.OPENCODE_AGENTSMD
OPENCODE_AGENTS = fixtures.OPENCODE_AGENTS
OPENCODE_SKILLS = fixtures.OPENCODE_SKILLS
OPENCODE_COMMANDS = fixtures.OPENCODE_COMMANDS
OPENCODE_PLUGINS = fixtures.OPENCODE_PLUGINS
CLAUDE_DIR = fixtures.CLAUDE_DIR
CLAUDE_TARGET = fixtures.CLAUDE_TARGET
CLAUDE_AGENTSMD = fixtures.CLAUDE_AGENTSMD
CLAUDE_AGENTS = fixtures.CLAUDE_AGENTS
CLAUDE_COMMANDS = fixtures.CLAUDE_COMMANDS
CLAUDE_SKILLS = fixtures.CLAUDE_SKILLS
CODEX_DIR = fixtures.CODEX_DIR
CODEX_TARGET = fixtures.CODEX_TARGET
CODEX_AGENTSMD = fixtures.CODEX_AGENTSMD
CODEX_AGENTS = fixtures.CODEX_AGENTS
CODEX_SKILLS = fixtures.CODEX_SKILLS
BACKUP_SUFFIX = fixtures.BACKUP_SUFFIX
SHARED_SKILLS = (
    "private-search",
    "project-design",
    "review-feature",
    "staffing",
    "webapp-design",
)
CORE_SKILLS = ("project-design", "review-feature", "staffing")
CORE_COMMANDS = (
    "design.md",
    "docs.md",
    "hire.md",
    "implement.md",
    "review.md",
    "testarch.md",
)
CODEX_ONLY_SKILLS = ("design", "docs", "hire", "implement", "testarch")
PLUGIN_ENTRY = "agent-identity.ts"
WEB_SKILL = "webapp-design"
NAS_SKILL = "private-search"
WEB_COMMAND = "webapp.md"
FOREIGN_SKILL = "local.md"
FOREIGN_BODY = "mine\n"
GHOST = "ghost"
GHOST_TARGET = "repo/skills/core/ghost"
ELSEWHERE = "home/elsewhere"


def children(sandbox: harness.Sandbox, relpath: str) -> list[str]:
    """The direct children of one sandbox directory, from the snapshot."""
    prefix = relpath.rstrip("/") + "/"
    names = {
        key[len(prefix) :].split("/")[0]
        for key in sandbox.snapshot()
        if key.startswith(prefix)
    }
    return sorted(names)


def links_under(sandbox: harness.Sandbox, relpath: str) -> dict[str, str]:
    """Every link below one sandbox directory: path -> stored link text."""
    prefix = relpath.rstrip("/") + "/"
    return {
        key: sandbox.readlink(key)
        for key, entry in sandbox.snapshot().items()
        if key.startswith(prefix) and entry.kind == "link"
    }


class LinkCases(harness.SandboxTestCase):
    def test_t0070_default_link_covers_the_opencode_tree(self) -> None:
        """T-0070: `link` with no tool links opencode only."""
        sandbox = self.sandbox()
        result = sandbox.run(["setup", "link"])
        self.assertExit(result, 0)
        snapshot = sandbox.snapshot()
        for name in ("AGENTS.md", "agents", "skills", "commands", "plugins"):
            self.assertIn(f"{OPENCODE_DIR}/{name}", snapshot, result.describe())
        self.assertEqual(
            snapshot[OPENCODE_AGENTSMD].kind, "link", result.describe()
        )
        self.assertEqual(snapshot[OPENCODE_AGENTS].kind, "link", result.describe())
        self.assertEqual(snapshot[OPENCODE_SKILLS].kind, "dir", result.describe())
        self.assertEqual(
            snapshot[OPENCODE_COMMANDS].kind, "dir", result.describe()
        )
        self.assertEqual(snapshot[OPENCODE_PLUGINS].kind, "dir", result.describe())
        self.assertEqual(
            snapshot[OPENCODE_TARGET].kind, "file", result.describe()
        )
        self.assertMissing(sandbox, CLAUDE_DIR, result)
        self.assertMissing(sandbox, CODEX_DIR, result)

    def test_t0071_two_tools_link_two_trees(self) -> None:
        """T-0071: `link claude,codex` builds both trees and no opencode one."""
        sandbox = self.sandbox()
        result = sandbox.run(["setup", "link", "claude,codex", "--host", "nixlab"])
        self.assertExit(result, 0)
        for path in (
            CLAUDE_TARGET,
            CLAUDE_AGENTSMD,
            CLAUDE_AGENTS,
            CLAUDE_COMMANDS,
            CLAUDE_SKILLS,
            CODEX_TARGET,
            CODEX_AGENTSMD,
            CODEX_AGENTS,
            CODEX_SKILLS,
        ):
            self.assertExists(sandbox, path, result)
        self.assertMissing(sandbox, OPENCODE_DIR, result)

    def test_t0072_every_link_points_into_the_sandbox_copy(self) -> None:
        """T-0072: each link resolves into the sandbox copy, never the real repo."""
        sandbox = self.sandbox()
        result = sandbox.run(["setup", "link"])
        self.assertExit(result, 0)
        links = links_under(sandbox, OPENCODE_DIR)
        self.assertTrue(links, result.describe())
        sandbox_repo = str(sandbox.path("repo"))
        real_repo = str(harness.REPO_ROOT)
        for path, target in links.items():
            self.assertTrue(
                target.startswith(sandbox_repo + "/"),
                f"{path} -> {target}\n{result.describe()}",
            )
            self.assertNotEqual(target, real_repo, result.describe())
            self.assertFalse(
                target.startswith(real_repo + "/"),
                f"{path} -> {target}\n{result.describe()}",
            )

    def test_t0073_shared_skills_link_flat_into_opencode(self) -> None:
        """T-0073: opencode gets one flat link per shared skill."""
        sandbox = self.sandbox()
        result = sandbox.run(["setup", "link"])
        self.assertExit(result, 0)
        self.assertEqual(
            children(sandbox, OPENCODE_SKILLS),
            list(SHARED_SKILLS),
            result.describe(),
        )
        for name in SHARED_SKILLS:
            entry = sandbox.snapshot()[f"{OPENCODE_SKILLS}/{name}"]
            self.assertEqual(entry.kind, "link", f"{name}\n{result.describe()}")

    def test_t0074_codex_links_shared_and_its_own_skills(self) -> None:
        """T-0074: codex gets the shared skills plus the five of its own."""
        sandbox = self.sandbox()
        result = sandbox.run(["setup", "link", "codex"])
        self.assertExit(result, 0)
        expected = sorted(set(SHARED_SKILLS) | set(CODEX_ONLY_SKILLS))
        self.assertEqual(
            children(sandbox, CODEX_SKILLS), expected, result.describe()
        )
        self.assertEqual(
            len(children(sandbox, CODEX_SKILLS)), 10, result.describe()
        )

    def test_t0075_second_link_changes_nothing(self) -> None:
        """T-0075: a second identical `link` exits 0 and changes no mtime."""
        sandbox = self.sandbox()
        self.assertExit(sandbox.run(["setup", "link"]), 0)
        before = sandbox.snapshot()
        result = sandbox.run(["setup", "link"])
        self.assertExit(result, 0)
        sandbox.assert_unchanged(before)

    def test_t0076_foreign_symlink_is_replaced_without_backup(self) -> None:
        """T-0076: a link pointing elsewhere is replaced in place, with no backup."""
        sandbox = self.sandbox()
        sandbox.symlink(OPENCODE_AGENTSMD, str(sandbox.path(ELSEWHERE)))
        result = sandbox.run(["setup", "link"])
        self.assertExit(result, 0)
        self.assertEqual(
            sandbox.snapshot()[OPENCODE_AGENTSMD].kind, "link", result.describe()
        )
        self.assertIn(
            str(sandbox.path("repo")),
            sandbox.readlink(OPENCODE_AGENTSMD),
            result.describe(),
        )
        self.assertMissing(sandbox, OPENCODE_AGENTSMD + BACKUP_SUFFIX, result)

    def test_t0077_foreign_file_at_a_file_entry_is_backed_up(self) -> None:
        """T-0077: a real file at a `file` destination moves to `.bak`."""
        sandbox = self.sandbox()
        sandbox.write_text(OPENCODE_AGENTSMD, FOREIGN_BODY)
        result = sandbox.run(["setup", "link"])
        self.assertExit(result, 0)
        self.assertEqual(
            sandbox.read_text(OPENCODE_AGENTSMD + BACKUP_SUFFIX),
            FOREIGN_BODY,
            result.describe(),
        )
        self.assertEqual(
            sandbox.snapshot()[OPENCODE_AGENTSMD].kind, "link", result.describe()
        )

    def test_t0078_whole_directory_symlink_becomes_a_real_directory(self) -> None:
        """T-0078: a whole-directory symlink at a `tree` destination is replaced."""
        sandbox = self.sandbox()
        sandbox.symlink(OPENCODE_SKILLS, str(sandbox.path("repo/skills")))
        result = sandbox.run(["setup", "link"])
        self.assertExit(result, 0)
        self.assertEqual(
            sandbox.snapshot()[OPENCODE_SKILLS].kind, "dir", result.describe()
        )
        self.assertEqual(
            children(sandbox, OPENCODE_SKILLS),
            list(SHARED_SKILLS),
            result.describe(),
        )
        self.assertMissing(sandbox, OPENCODE_SKILLS + BACKUP_SUFFIX, result)

    def test_t0079_foreign_entry_inside_a_linked_directory_is_backed_up(self) -> None:
        """T-0079: a real file at a linked entry moves to `<entry>.bak`."""
        sandbox = self.sandbox()
        sandbox.write_text(f"{OPENCODE_SKILLS}/staffing", FOREIGN_BODY)
        result = sandbox.run(["setup", "link"])
        self.assertExit(result, 0)
        self.assertEqual(
            sandbox.read_text(f"{OPENCODE_SKILLS}/staffing{BACKUP_SUFFIX}"),
            FOREIGN_BODY,
            result.describe(),
        )
        self.assertEqual(
            sandbox.snapshot()[f"{OPENCODE_SKILLS}/staffing"].kind,
            "link",
            result.describe(),
        )

    def test_t0080_group_core_links_only_core_members(self) -> None:
        """T-0080: `--group core` links the core skills and commands only."""
        sandbox = self.sandbox()
        result = sandbox.run(["setup", "link", "--group", "core"])
        self.assertExit(result, 0)
        self.assertEqual(
            children(sandbox, OPENCODE_SKILLS),
            list(CORE_SKILLS),
            result.describe(),
        )
        self.assertEqual(
            children(sandbox, OPENCODE_COMMANDS),
            list(CORE_COMMANDS),
            result.describe(),
        )
        self.assertMissing(sandbox, f"{OPENCODE_SKILLS}/{WEB_SKILL}", result)
        self.assertMissing(sandbox, f"{OPENCODE_SKILLS}/{NAS_SKILL}", result)
        self.assertMissing(sandbox, f"{OPENCODE_COMMANDS}/{WEB_COMMAND}", result)
        self.assertMissing(sandbox, f"{OPENCODE_PLUGINS}/{PLUGIN_ENTRY}", result)

    def test_t0081_narrowing_a_group_removes_links_and_keeps_files(self) -> None:
        """T-0081: a group run removes out-of-group links and keeps a local file."""
        sandbox = self.sandbox()
        self.assertExit(sandbox.run(["setup", "link"]), 0)
        sandbox.write_text(f"{OPENCODE_SKILLS}/{FOREIGN_SKILL}", FOREIGN_BODY)
        result = sandbox.run(["setup", "link", "--group", "core"])
        self.assertExit(result, 0)
        self.assertMissing(sandbox, f"{OPENCODE_SKILLS}/{WEB_SKILL}", result)
        self.assertMissing(sandbox, f"{OPENCODE_SKILLS}/{NAS_SKILL}", result)
        self.assertMissing(sandbox, f"{OPENCODE_PLUGINS}/{PLUGIN_ENTRY}", result)
        self.assertExists(sandbox, f"{OPENCODE_SKILLS}/{FOREIGN_SKILL}", result)
        self.assertEqual(
            children(sandbox, OPENCODE_SKILLS),
            sorted(list(CORE_SKILLS) + [FOREIGN_SKILL]),
            result.describe(),
        )

    def test_t0082_group_selection_matches_list_groups(self) -> None:
        """T-0082: each accepted group form links exactly that group's members."""
        expectations = {
            ("--group", "web"): (("webapp-design",), ("webapp.md",)),
            ("--group", "nas"): (("private-search",), ()),
            (
                "--group",
                "core,web",
            ): (
                ("project-design", "review-feature", "staffing", "webapp-design"),
                (
                    "design.md",
                    "docs.md",
                    "hire.md",
                    "implement.md",
                    "review.md",
                    "testarch.md",
                    "webapp.md",
                ),
            ),
            ("--group=web",): (("webapp-design",), ("webapp.md",)),
        }
        for args, (skills, commands) in expectations.items():
            with self.subTest(args=args):
                sandbox = self.sandbox()
                result = sandbox.run(["setup", "link", *args])
                self.assertExit(result, 0)
                self.assertEqual(
                    children(sandbox, OPENCODE_SKILLS),
                    list(skills),
                    result.describe(),
                )
                self.assertEqual(
                    children(sandbox, OPENCODE_COMMANDS),
                    list(commands),
                    result.describe(),
                )

    def test_t0084_all_cannot_be_combined(self) -> None:
        """T-0084: `all` with another group is refused."""
        result = self.sandbox().run(["setup", "link", "--group", "all,web"])
        self.assertExit(result, 1)
        self.assertOnStderr("cannot be combined", result)

    def test_t0085_unknown_group_lists_the_available_ones(self) -> None:
        """T-0085: an unknown group is refused and the real names are listed."""
        result = self.sandbox().run(["setup", "link", "--group", "bogus"])
        self.assertExit(result, 1)
        self.assertOnStderr("Unknown skill group", result)
        for name in ("core", "web", "nas", "all"):
            self.assertOnStderr(name, result)

    def test_t0086_empty_group_name_is_refused(self) -> None:
        """T-0086: an empty group name is refused."""
        result = self.sandbox().run(["setup", "link", "--group", ""])
        self.assertExit(result, 1)
        self.assertOnStderr("Empty skill group name", result)

    def test_t0087_link_dry_run_reports_and_writes_nothing(self) -> None:
        """T-0087: `link --dry-run` prints what it would do and writes nothing."""
        sandbox = self.sandbox()
        before = sandbox.snapshot()
        result = sandbox.run(["setup", "link", "--dry-run"])
        self.assertExit(result, 0)
        self.assertOnStdout("Would ", result)
        sandbox.assert_unchanged(before)

    def test_t0088_failed_render_stops_the_link(self) -> None:
        """T-0088: a failed render stops the tool before its first link."""
        sandbox = self.sandbox(env={"FAKE_OPENCODE_MODE": "fail"})
        result = sandbox.run(["setup", "link"])
        self.assertExit(result, 2)
        self.assertMissing(sandbox, OPENCODE_AGENTSMD, result)
        self.assertMissing(sandbox, OPENCODE_TARGET, result)

    def test_t0089_missing_entries_source_stops_the_tool(self) -> None:
        """T-0089: a missing `entries` source exits 2 after the earlier entries."""
        sandbox = self.sandbox()
        sandbox.remove("repo/claude/commands")
        result = sandbox.run(["setup", "link", "claude"])
        self.assertExit(result, 2)
        self.assertOnStderr("Source not found for claude", result)
        self.assertExists(sandbox, CLAUDE_TARGET, result)
        self.assertExists(sandbox, CLAUDE_AGENTS, result)
        self.assertMissing(sandbox, CLAUDE_COMMANDS, result)

    def test_t0090_codex_skill_name_collision(self) -> None:
        """T-0090: a codex skill that shares a shared-skill name is refused."""
        sandbox = self.sandbox()
        sandbox.write_text("repo/codex/skills/staffing/SKILL.md", "duplicate\n")
        result = sandbox.run(["setup", "link", "codex"])
        self.assertExit(result, 1)
        self.assertOnStderr("Skill name collision", result)

    def test_t0091_codex_skill_in_no_group(self) -> None:
        """T-0091: a codex skill that belongs to no group is refused."""
        sandbox = self.sandbox()
        sandbox.write_text("repo/codex/skills/orphan/SKILL.md", "orphan\n")
        result = sandbox.run(["setup", "link", "codex"])
        self.assertExit(result, 1)
        self.assertOnStderr("in no group", result)

    def test_t0092_list_groups_writes_nothing(self) -> None:
        """T-0092: `list-groups` leaves the tree identical."""
        sandbox = self.sandbox()
        before = sandbox.snapshot()
        result = sandbox.run(["setup", "list-groups"])
        self.assertExit(result, 0)
        sandbox.assert_unchanged(before)

    def test_t0093_missing_dir_source_is_created_in_the_repo(self) -> None:
        """T-0093: a missing `dir` source is created in the copy, then linked."""
        sandbox = self.sandbox()
        sandbox.remove("repo/claude/agents")
        result = sandbox.run(["setup", "link", "claude"])
        self.assertExit(result, 0)
        self.assertEqual(
            sandbox.snapshot()["repo/claude/agents"].kind,
            "dir",
            result.describe(),
        )
        self.assertEqual(
            sandbox.snapshot()[CLAUDE_AGENTS].kind, "link", result.describe()
        )

    def test_t0094_missing_file_source_exits_2(self) -> None:
        """T-0094: a missing `file` source exits 2 with `Source not found`."""
        sandbox = self.sandbox()
        sandbox.remove("repo/claude/CLAUDE.md")
        result = sandbox.run(["setup", "link", "claude"])
        self.assertExit(result, 2)
        self.assertOnStderr("Source not found", result)

    def test_t0095_foreign_file_at_a_tree_destination_is_backed_up(self) -> None:
        """T-0095: a real file at a `tree` destination moves to `skills.bak`."""
        sandbox = self.sandbox()
        sandbox.write_text(OPENCODE_SKILLS, FOREIGN_BODY)
        result = sandbox.run(["setup", "link"])
        self.assertExit(result, 0)
        self.assertEqual(
            sandbox.read_text(OPENCODE_SKILLS + BACKUP_SUFFIX),
            FOREIGN_BODY,
            result.describe(),
        )
        self.assertEqual(
            sandbox.snapshot()[OPENCODE_SKILLS].kind, "dir", result.describe()
        )
        self.assertEqual(
            children(sandbox, OPENCODE_SKILLS),
            list(SHARED_SKILLS),
            result.describe(),
        )

    def test_t0096_stale_link_to_a_deleted_source_is_removed(self) -> None:
        """T-0096: a link whose source is gone is removed; foreign files stay."""
        sandbox = self.sandbox()
        sandbox.symlink(f"{OPENCODE_SKILLS}/{GHOST}", str(sandbox.path(GHOST_TARGET)))
        self.assertFalse(sandbox.exists(GHOST_TARGET), GHOST_TARGET)
        result = sandbox.run(["setup", "link"])
        self.assertExit(result, 0)
        self.assertMissing(sandbox, f"{OPENCODE_SKILLS}/{GHOST}", result)
        self.assertEqual(
            children(sandbox, OPENCODE_SKILLS),
            list(SHARED_SKILLS),
            result.describe(),
        )
