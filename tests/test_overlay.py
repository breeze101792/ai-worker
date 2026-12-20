"""Cases L — custom overlay (T-0200…T-0216)."""

from __future__ import annotations

import json
import tomllib

from tests import fixtures, harness

OPENCODE_TARGET = fixtures.OPENCODE_TARGET
OPENCODE_SKILLS = fixtures.OPENCODE_SKILLS
CLAUDE_TARGET = fixtures.CLAUDE_TARGET
CLAUDE_AGENTSMD = fixtures.CLAUDE_AGENTSMD
CLAUDE_SKILLS = fixtures.CLAUDE_SKILLS
CODEX_TARGET = fixtures.CODEX_TARGET
CODEX_SKILLS = fixtures.CODEX_SKILLS
CODEX_SOURCE = fixtures.CODEX_SOURCE
CODEX_DIR = fixtures.CODEX_DIR
CLAUDE_DIR = fixtures.CLAUDE_DIR
BACKUP_SUFFIX = fixtures.BACKUP_SUFFIX
OLLAMA_LOG = fixtures.OLLAMA_LOG

CUSTOM_DIR = "custom_llm"
CUSTOM_PROMPT = f"{CUSTOM_DIR}/AGENTS.md"
CUSTOM_SKILLS = f"{CUSTOM_DIR}/skills"
OPENCODE_LOCAL = "home/.config/opencode/LOCAL.md"
CLAUDE_LOCAL = "home/.claude/LOCAL.md"
OPENCODE_INSTRUCTION = "~/.config/opencode/LOCAL.md"
CLAUDE_IMPORT = "@~/.claude/LOCAL.md"
OVERLAY_TEXT = "HOST-NOTE"
ELSEWHERE = "home/elsewhere.md"
ELSEWHERE_BODY = "elsewhere\n"
SKILL_BODY = "# skill\n"
GENERAL_KEY = "developer_instructions"
CODEX_SKILL_ONE = "codex/skills/one"
SHARED_SKILL_ONE = "repo/skills/core/one"


def overlay_skill(sandbox: harness.Sandbox, name: str) -> None:
    """Create one overlay skill directory with the minimum SKILL.md."""
    sandbox.write_text(f"{CUSTOM_SKILLS}/{name}/SKILL.md", SKILL_BODY)


def codex_developer(sandbox: harness.Sandbox) -> str:
    """The `developer_instructions` value of the installed Codex target."""
    document = tomllib.loads(sandbox.read_text(CODEX_TARGET))
    return document[GENERAL_KEY]


def general_developer(sandbox: harness.Sandbox) -> str:
    """The `developer_instructions` value of the general Codex source."""
    document = tomllib.loads(sandbox.read_text(CODEX_SOURCE))
    return document[GENERAL_KEY]


def opencode_instructions(sandbox: harness.Sandbox) -> list[str]:
    """The `instructions` list of the installed opencode target."""
    text = sandbox.read_text(OPENCODE_TARGET)
    return json.loads(text.split("\n", 1)[1])["instructions"]


def custom_link(sandbox: harness.Sandbox, name: str) -> str:
    """The absolute source an overlay link in the sandbox points at."""
    return f"{sandbox.root}/{CUSTOM_DIR}/{name}"


class OverlayCases(harness.SandboxTestCase):
    def test_t0200_no_overlay_changes_nothing(self) -> None:
        """T-0200: link creates the empty overlay; no prompt or skill is linked."""
        sandbox = self.sandbox()
        before = sandbox.snapshot()
        dry = sandbox.run(["setup", "link", "opencode,claude,codex",
                           "--host", "nixlab", "--dry-run"])
        self.assertExit(dry, 0)
        self.assertOnStdout("Would create custom overlay", dry)
        sandbox.assert_unchanged(before)
        result = sandbox.run(["setup", "link", "opencode,claude,codex",
                              "--host", "nixlab"])
        self.assertExit(result, 0)
        self.assertExists(sandbox, f"{CUSTOM_DIR}/skills", result)
        self.assertMissing(sandbox, CUSTOM_PROMPT, result)
        self.assertMissing(sandbox, OPENCODE_LOCAL, result)
        self.assertMissing(sandbox, CLAUDE_LOCAL, result)
        self.assertEqual(codex_developer(sandbox), general_developer(sandbox))

    def test_t0201_default_overlay_links_prompt_and_skills(self) -> None:
        """T-0201: the sibling custom_llm links prompt and skills into all tools."""
        sandbox = self.sandbox()
        sandbox.write_text(CUSTOM_PROMPT, OVERLAY_TEXT + "\n")
        overlay_skill(sandbox, "one")
        overlay_skill(sandbox, "two")
        result = sandbox.run(["setup", "link", "opencode,claude,codex",
                              "--host", "nixlab"])
        self.assertExit(result, 0)
        self.assertEqual(
            sandbox.readlink(OPENCODE_LOCAL), custom_link(sandbox, "AGENTS.md")
        )
        self.assertEqual(
            sandbox.readlink(CLAUDE_LOCAL), custom_link(sandbox, "AGENTS.md")
        )
        for skills in (OPENCODE_SKILLS, CLAUDE_SKILLS, CODEX_SKILLS):
            for name in ("one", "two"):
                self.assertEqual(
                    sandbox.readlink(f"{skills}/{name}"),
                    custom_link(sandbox, f"skills/{name}"),
                    result.describe(),
                )

    def test_t0202_environment_overrides_the_folder(self) -> None:
        """T-0202: CUSTOM_LLM_DIR replaces the sibling default for link and Codex."""
        sandbox = self.sandbox()
        real = sandbox.root / "overlay-real"
        elsewhere = sandbox.root / "elsewhere"
        sandbox.write_text("overlay-real/AGENTS.md", "ELSE\n")
        sandbox.symlink("elsewhere", str(real))
        result = sandbox.run(
            ["setup", "link", "opencode,codex", "--host", "nixlab"],
            env={"CUSTOM_LLM_DIR": str(elsewhere)},
        )
        self.assertExit(result, 0)
        self.assertEqual(
            sandbox.readlink(OPENCODE_LOCAL), str(real / "AGENTS.md")
        )
        self.assertNotIn("..", sandbox.readlink(OPENCODE_LOCAL))
        self.assertTrue(codex_developer(sandbox).endswith("ELSE"))

        # The overlay is reached through a symlink; removing its prompt must
        # still remove the link that points into the real folder.
        sandbox.remove("overlay-real/AGENTS.md")
        stale = sandbox.run(
            ["setup", "link", "opencode", "--host", "nixlab"],
            env={"CUSTOM_LLM_DIR": str(elsewhere)},
        )
        self.assertExit(stale, 0)
        self.assertMissing(sandbox, OPENCODE_LOCAL, stale)

    def test_t0203_hooks_and_codex_text(self) -> None:
        """T-0203: both include hooks exist and Codex carries the overlay text."""
        sandbox = self.sandbox()
        sandbox.write_text(CUSTOM_PROMPT, OVERLAY_TEXT + "\n")
        result = sandbox.run(["setup", "link", "opencode,claude,codex",
                              "--host", "nixlab"])
        self.assertExit(result, 0)
        self.assertIn(OPENCODE_INSTRUCTION, opencode_instructions(sandbox))
        claude = sandbox.read_text(CLAUDE_AGENTSMD).rstrip().splitlines()
        self.assertEqual(claude[-1], CLAUDE_IMPORT)
        self.assertEqual(
            codex_developer(sandbox),
            f"{general_developer(sandbox)}\n\n{OVERLAY_TEXT}",
        )

    def test_t0204_skills_without_prompt(self) -> None:
        """T-0204: skills link while AGENTS.md is absent; no prompt link is made."""
        sandbox = self.sandbox()
        overlay_skill(sandbox, "one")
        result = sandbox.run(["setup", "link", "opencode,claude,codex",
                              "--host", "nixlab"])
        self.assertExit(result, 0)
        self.assertMissing(sandbox, OPENCODE_LOCAL, result)
        self.assertMissing(sandbox, CLAUDE_LOCAL, result)
        for skills in (OPENCODE_SKILLS, CLAUDE_SKILLS, CODEX_SKILLS):
            self.assertEqual(
                sandbox.readlink(f"{skills}/one"),
                custom_link(sandbox, "skills/one"),
            )
        self.assertEqual(codex_developer(sandbox), general_developer(sandbox))

    def test_t0205_group_filter_does_not_touch_overlay_skills(self) -> None:
        """T-0205: --group filters repo members only; overlay skills always link."""
        sandbox = self.sandbox()
        overlay_skill(sandbox, "one")
        result = sandbox.run(["setup", "link", "--group", "core",
                              "--host", "nixlab"])
        self.assertExit(result, 0)
        self.assertEqual(
            sandbox.readlink(f"{OPENCODE_SKILLS}/one"),
            custom_link(sandbox, "skills/one"),
        )
        self.assertMissing(sandbox, f"{OPENCODE_SKILLS}/webapp-design", result)

        # A later group-selected run must keep the overlay links: they are not
        # members of any repo group.
        sandbox.write_text(CUSTOM_PROMPT, OVERLAY_TEXT + "\n")
        full = sandbox.run(["setup", "link", "--host", "nixlab"])
        self.assertExit(full, 0)
        narrowed = sandbox.run(["setup", "link", "--group", "core",
                                "--host", "nixlab"])
        self.assertExit(narrowed, 0)
        self.assertEqual(
            sandbox.readlink(OPENCODE_LOCAL), custom_link(sandbox, "AGENTS.md")
        )
        self.assertEqual(
            sandbox.readlink(f"{OPENCODE_SKILLS}/one"),
            custom_link(sandbox, "skills/one"),
        )

        other = self.sandbox()
        other.write_text(CUSTOM_PROMPT, OVERLAY_TEXT + "\n")
        overlay_skill(other, "one")
        result = other.run(["setup", "link", "claude", "--host", "nixlab"],
                           env={"SKILL_GROUP": "web"})
        self.assertExit(result, 0)
        self.assertEqual(
            other.readlink(f"{CLAUDE_SKILLS}/one"),
            custom_link(other, "skills/one"),
        )
        self.assertMissing(other, f"{CLAUDE_SKILLS}/staffing", result)
        self.assertExists(other, f"{CLAUDE_SKILLS}/webapp-design", result)

    def test_t0206_name_collision_stops_the_run(self) -> None:
        """T-0206: a shared or Codex-own name collides; nothing is linked."""
        sandbox = self.sandbox()
        sandbox.write_text(CUSTOM_PROMPT, OVERLAY_TEXT + "\n")
        overlay_skill(sandbox, "one")
        overlay_skill(sandbox, "staffing")
        result = sandbox.run(["setup", "link", "opencode,codex",
                              "--host", "nixlab"])
        self.assertExit(result, 1)
        self.assertOnStderr("Custom skill name collision: staffing", result)
        self.assertMissing(sandbox, f"{OPENCODE_SKILLS}/one", result)

        own = self.sandbox()
        overlay_skill(own, "one")
        overlay_skill(own, "design")
        result = own.run(["setup", "link", "codex", "--host", "nixlab"])
        self.assertExit(result, 1)
        self.assertOnStderr("Custom skill name collision: design", result)
        self.assertMissing(own, f"{CODEX_SKILLS}/one", result)

    def test_t0207_stale_overlay_links_are_removed(self) -> None:
        """T-0207: removed sources lose their links; foreign entries stay."""
        sandbox = self.sandbox()
        sandbox.write_text(CUSTOM_PROMPT, OVERLAY_TEXT + "\n")
        overlay_skill(sandbox, "one")
        overlay_skill(sandbox, "two")
        first = sandbox.run(["setup", "link", "opencode,claude,codex",
                             "--host", "nixlab"])
        self.assertExit(first, 0)
        sandbox.remove(f"{CUSTOM_SKILLS}/two")
        sandbox.remove(CUSTOM_PROMPT)
        sandbox.symlink(f"{CLAUDE_SKILLS}/mine.md", str(sandbox.path(ELSEWHERE)))
        sandbox.write_text(f"{CLAUDE_SKILLS}/note/keep.txt", "keep\n")
        result = sandbox.run(["setup", "link", "opencode,claude,codex",
                              "--host", "nixlab"])
        self.assertExit(result, 0)
        self.assertMissing(sandbox, OPENCODE_LOCAL, result)
        self.assertMissing(sandbox, CLAUDE_LOCAL, result)
        for skills in (OPENCODE_SKILLS, CLAUDE_SKILLS, CODEX_SKILLS):
            self.assertMissing(sandbox, f"{skills}/two", result)
            self.assertEqual(
                sandbox.readlink(f"{skills}/one"),
                custom_link(sandbox, "skills/one"),
            )
        self.assertTrue(sandbox.exists(f"{CLAUDE_SKILLS}/mine.md"))
        self.assertTrue(sandbox.exists(f"{CLAUDE_SKILLS}/note/keep.txt"))

    def test_t0208_replacement_rules_at_custom_destinations(self) -> None:
        """T-0208: a real entry is backed up; a foreign symlink is replaced."""
        sandbox = self.sandbox()
        sandbox.write_text(CUSTOM_PROMPT, OVERLAY_TEXT + "\n")
        overlay_skill(sandbox, "one")
        sandbox.write_text(ELSEWHERE, ELSEWHERE_BODY)
        sandbox.write_text(f"{CLAUDE_SKILLS}/one", "real\n")
        sandbox.symlink(CLAUDE_LOCAL, str(sandbox.path(ELSEWHERE)))
        result = sandbox.run(["setup", "link", "claude", "--host", "nixlab"])
        self.assertExit(result, 0)
        self.assertEqual(
            sandbox.read_text(f"{CLAUDE_SKILLS}/one{BACKUP_SUFFIX}"), "real\n"
        )
        self.assertEqual(
            sandbox.readlink(f"{CLAUDE_SKILLS}/one"),
            custom_link(sandbox, "skills/one"),
        )
        self.assertEqual(
            sandbox.readlink(CLAUDE_LOCAL), custom_link(sandbox, "AGENTS.md")
        )
        self.assertEqual(sandbox.read_text(ELSEWHERE), ELSEWHERE_BODY)
        self.assertFalse(sandbox.exists(f"{CLAUDE_LOCAL}{BACKUP_SUFFIX}"))

    def test_t0209_dry_run_and_idempotence(self) -> None:
        """T-0209: --dry-run writes nothing; a second link changes nothing."""
        sandbox = self.sandbox()
        sandbox.write_text(CUSTOM_PROMPT, OVERLAY_TEXT + "\n")
        overlay_skill(sandbox, "one")
        before = sandbox.snapshot()
        result = sandbox.run(["setup", "link", "opencode,claude,codex",
                              "--host", "nixlab", "--dry-run"])
        self.assertExit(result, 0)
        self.assertOnStdout(
            f"Would link (opencode): {sandbox.path(OPENCODE_LOCAL)}", result
        )
        self.assertOnStdout(str(sandbox.path(f"{CUSTOM_SKILLS}/one")), result)
        sandbox.assert_unchanged(before)
        first = sandbox.run(["setup", "link", "opencode,claude,codex",
                             "--host", "nixlab"])
        self.assertExit(first, 0)
        sandbox.remove(f"{CUSTOM_SKILLS}/one")
        sandbox.remove(CUSTOM_PROMPT)
        stale = sandbox.snapshot()
        removal = sandbox.run(["setup", "link", "opencode,claude,codex",
                               "--host", "nixlab", "--dry-run"])
        self.assertExit(removal, 0)
        self.assertOnStdout(
            f"Would remove: {sandbox.path(OPENCODE_LOCAL)}", removal
        )
        self.assertOnStdout(
            f"Would remove: {sandbox.path(f'{OPENCODE_SKILLS}/one')}", removal
        )
        sandbox.assert_unchanged(stale)
        restored = sandbox.run(["setup", "link", "opencode,claude,codex",
                                "--host", "nixlab"])
        self.assertExit(restored, 0)
        settled = sandbox.snapshot()
        result = sandbox.run(["setup", "link", "opencode,claude,codex",
                              "--host", "nixlab"])
        self.assertExit(result, 0)
        sandbox.assert_unchanged(settled)

    def test_t0210_codex_drift_includes_the_overlay(self) -> None:
        """T-0210: editing AGENTS.md drifts the Codex target only."""
        sandbox = self.sandbox()
        sandbox.write_text(CUSTOM_PROMPT, "NOTE-A\n")
        first = sandbox.run(["setup", "render", "--host", "nixlab"])
        self.assertExit(first, 0)
        self.assertIn("NOTE-A", codex_developer(sandbox))
        sandbox.write_text(CUSTOM_PROMPT, "NOTE-A\nNOTE-B\n")
        before = sandbox.snapshot()
        check = sandbox.run(["setup", "render", "--host", "nixlab", "--check"])
        self.assertExit(check, 1)
        self.assertOnStdout("NOTE-B", check)
        sandbox.assert_unchanged(before)
        dry = sandbox.run(["setup", "render", "--host", "nixlab", "--dry-run"])
        self.assertExit(dry, 0)
        self.assertOnStdout("NOTE-B", dry)
        sandbox.assert_unchanged(before)
        install = sandbox.run(["setup", "render", "--host", "nixlab"])
        self.assertExit(install, 0)
        text = codex_developer(sandbox)
        self.assertIn("NOTE-A", text)
        self.assertIn("NOTE-B", text)

    def test_t0211_renderer_uses_custom_dir_and_env(self) -> None:
        """T-0211: --custom-dir wins over CUSTOM_LLM_DIR for the Codex append."""
        sandbox = self.sandbox()
        first_dir = sandbox.root / "a"
        second_dir = sandbox.root / "b"
        sandbox.write_text("a/AGENTS.md", "AAA\n")
        sandbox.write_text("b/AGENTS.md", "BBB\n")
        result = sandbox.run(
            ["render", "--host", "nixlab", "--custom-dir", str(first_dir),
             "codex"],
            env={"CUSTOM_LLM_DIR": str(second_dir)},
        )
        self.assertExit(result, 0)
        text = codex_developer(sandbox)
        self.assertIn("AAA", text)
        self.assertNotIn("BBB", text)

        other = self.sandbox()
        other.write_text("a/AGENTS.md", "AAA\n")
        other.write_text("b/AGENTS.md", "BBB\n")
        result = other.run(
            ["render", "--host", "nixlab", "codex"],
            env={"CUSTOM_LLM_DIR": str(other.root / "b")},
        )
        self.assertExit(result, 0)
        text = codex_developer(other)
        self.assertIn("BBB", text)
        self.assertNotIn("AAA", text)

    def test_t0212_all_links_the_overlay_for_the_default_tool(self) -> None:
        """T-0212: `all` runs link, which links the overlay for opencode."""
        sandbox = self.sandbox()
        sandbox.write_text(CUSTOM_PROMPT, OVERLAY_TEXT + "\n")
        overlay_skill(sandbox, "one")
        result = sandbox.run(["setup", "all", "--host", "nixlab"],
                             env={"FAKE_OLLAMA_LOG": OLLAMA_LOG})
        self.assertExit(result, 0)
        self.assertEqual(
            sandbox.readlink(OPENCODE_LOCAL), custom_link(sandbox, "AGENTS.md")
        )
        self.assertEqual(
            sandbox.readlink(f"{OPENCODE_SKILLS}/one"),
            custom_link(sandbox, "skills/one"),
        )
        self.assertMissing(sandbox, CLAUDE_DIR, result)
        self.assertMissing(sandbox, CODEX_DIR, result)

    def test_t0213_overlay_text_is_not_expanded(self) -> None:
        """T-0213: ${NAME} in the overlay stays literal."""
        sandbox = self.sandbox()
        sandbox.write_text(CUSTOM_PROMPT, "${NOT_SET_ANYWHERE}\n")
        result = sandbox.run(["render", "--host", "nixlab", "codex"])
        self.assertExit(result, 0)
        self.assertIn("${NOT_SET_ANYWHERE}", codex_developer(sandbox))

    def test_t0214_codex_encodes_any_overlay_content(self) -> None:
        """T-0214: quotes, backslashes, and newlines stay valid TOML."""
        sandbox = self.sandbox()
        first = sandbox.run(["render", "--host", "nixlab", "codex"])
        self.assertExit(first, 0)
        general = general_developer(sandbox)
        overlay = 'line "one"\nback\\slash\nlast line'
        sandbox.write_text(CUSTOM_PROMPT, overlay + "\n")
        result = sandbox.run(["render", "--host", "nixlab", "codex"])
        self.assertExit(result, 0)
        self.assertEqual(
            codex_developer(sandbox), f"{general}\n\n{overlay}"
        )
        check = sandbox.run(["render", "--host", "nixlab", "--check", "codex"])
        self.assertExit(check, 0)

    def test_t0215_no_link_without_agents_md_leaves_entries(self) -> None:
        """T-0215: with no AGENTS.md, existing entries at LOCAL.md are untouched."""
        sandbox = self.sandbox()
        sandbox.write_text(CLAUDE_LOCAL, "real\n")
        sandbox.write_text(ELSEWHERE, ELSEWHERE_BODY)
        sandbox.symlink(OPENCODE_LOCAL, str(sandbox.path(ELSEWHERE)))
        before = sandbox.snapshot()
        result = sandbox.run(["setup", "link", "opencode,claude",
                              "--host", "nixlab"])
        self.assertExit(result, 0)
        for path in (OPENCODE_LOCAL, CLAUDE_LOCAL):
            sandbox.assert_unchanged(before, within=path)
        self.assertFalse(sandbox.exists(f"{CLAUDE_LOCAL}{BACKUP_SUFFIX}"))

    def test_t0217_overlay_path_must_be_a_directory(self) -> None:
        """T-0217: a plain file at the overlay path is refused, not overwritten."""
        sandbox = self.sandbox()
        sandbox.write_text(CUSTOM_DIR, "not a folder\n")
        result = sandbox.run(["setup", "link", "opencode", "--host", "nixlab"])
        self.assertExit(result, 1)
        self.assertOnStderr("Custom overlay is not a directory:", result)
        self.assertEqual(sandbox.read_text(CUSTOM_DIR), "not a folder\n")

    def test_t0216_overlay_name_collision_writes_nothing(self) -> None:
        """T-0216: a later repo skill with an overlay name stops the next run."""
        sandbox = self.sandbox()
        overlay_skill(sandbox, "one")
        first = sandbox.run(["setup", "link", "opencode", "--host", "nixlab"])
        self.assertExit(first, 0)
        sandbox.write_text(f"{SHARED_SKILL_ONE}/SKILL.md", SKILL_BODY)
        before = sandbox.snapshot()
        result = sandbox.run(["setup", "link", "opencode", "--host", "nixlab"])
        self.assertExit(result, 1)
        self.assertOnStderr("Custom skill name collision: one", result)
        sandbox.assert_unchanged(before)
        self.assertEqual(
            sandbox.readlink(f"{OPENCODE_SKILLS}/one"),
            custom_link(sandbox, "skills/one"),
        )
        self.assertFalse(
            sandbox.exists(f"{OPENCODE_SKILLS}/one{BACKUP_SUFFIX}")
        )
