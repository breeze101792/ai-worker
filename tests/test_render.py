"""Cases D — render and `render-configs.py` (T-0040…T-0069)."""

from __future__ import annotations

import json
import tomllib

from tests import fixtures, harness

OPENCODE_TARGET = fixtures.OPENCODE_TARGET
CLAUDE_TARGET = fixtures.CLAUDE_TARGET
CODEX_TARGET = fixtures.CODEX_TARGET
TARGETS = fixtures.TARGETS
OPENCODE_SOURCE = fixtures.OPENCODE_SOURCE
CLAUDE_SOURCE = fixtures.CLAUDE_SOURCE
BACKUP_SUFFIX = fixtures.BACKUP_SUFFIX
OPENCODE_LOG = fixtures.OPENCODE_LOG
VERIFY_ARGV = fixtures.VERIFY_ARGV
OPENCODE_MARKER = fixtures.OPENCODE_MARKER
CODEX_MARKER = fixtures.CODEX_MARKER
CLAUDE_MARKER_KEY = fixtures.CLAUDE_MARKER_KEY
MODES = fixtures.TARGET_MODES
SECRET_PROFILE = "repo/hosts/sec.jsonc"
SECRET_PROFILE_BODY = """{
  "claude": {
    "env": {
      "ANTHROPIC_AUTH_TOKEN": "sk-test-SECRET123",
      "EXTRA": "sk-test-SECRET456"
    }
  }
}
"""
SECRET_MODEL = "TEST_MODEL"
SECRET_URL = "TEST_URL"
ENV_PROFILE = "repo/hosts/env.jsonc"
ENV_PROFILE_BODY = """{
  "opencode": {
    "model": "${TEST_MODEL}",
    "provider": {
      "ollama": {
        "options": {
          "baseURL": "${TEST_URL}"
        }
      }
    }
  }
}
"""
ENV_MODEL_VALUE = "probe/model-a"
ENV_URL_VALUE = "http://probe.invalid:1234/v1"
BAD_PROFILE = "repo/hosts/bad.jsonc"
BAD_PROFILE_BODY = '{\n  "bogus": 1\n}\n'
BROKEN_PROFILE = "repo/hosts/broken.jsonc"
BROKEN_PROFILE_BODY = '{\n  "pull": [\n'
CORRUPT_JSON = '{"a": \n'
HOST_ENV_PREFIX = "ANTHROPIC_"
FOREIGN_CLAUDE = '{"mine": true}\n'
FOREIGN_CLAUDE_AGAIN = '{"mine": 2}\n'
FOREIGN_CODEX = 'own_setting = true\n'
OLDER_BACKUP = "older backup\n"
NEWER_BACKUP = "newer backup\n"
ELSEWHERE = "home/elsewhere.json"
ELSEWHERE_BODY = '{"elsewhere": true}\n'
MASKED_VALUE = '"***"'
SECRET_ONE = "sk-test-SECRET123"
SECRET_TWO = "sk-test-SECRET456"


def parse_opencode(text: str) -> dict:
    """Parse a rendered opencode target: the marker line, then plain JSON."""
    return json.loads(text.split("\n", 1)[1])


def first_line(text: str) -> str:
    return text.split("\n", 1)[0]


class RenderCases(harness.SandboxTestCase):
    def test_t0040_render_installs_three_targets_with_modes_and_markers(self) -> None:
        """T-0040: `render --host` installs all three targets with their modes."""
        sandbox = self.sandbox()
        result = sandbox.run(["setup", "render", "--host", "nixlab"])
        self.assertExit(result, 0)
        snapshot = sandbox.snapshot()
        for target, mode in MODES.items():
            self.assertIn(target, snapshot, result.describe())
            self.assertEqual(snapshot[target].mode, mode, result.describe())
            self.assertEqual(snapshot[target].kind, "file", result.describe())

        opencode = sandbox.read_text(OPENCODE_TARGET)
        codex = sandbox.read_text(CODEX_TARGET)
        self.assertTrue(
            first_line(opencode).startswith(OPENCODE_MARKER), result.describe()
        )
        self.assertTrue(
            first_line(codex).startswith(CODEX_MARKER), result.describe()
        )
        claude = json.loads(sandbox.read_text(CLAUDE_TARGET))
        self.assertIn(CLAUDE_MARKER_KEY, claude, result.describe())
        composed = parse_opencode(opencode)
        self.assertIn("provider", composed, result.describe())
        self.assertIn("ollama", composed["provider"], result.describe())

    def test_t0041_hostless_render_carries_no_provider(self) -> None:
        """T-0041: a hostless render installs the general sources alone."""
        sandbox = self.sandbox()
        result = sandbox.run(["setup", "render"])
        self.assertExit(result, 0)
        composed = parse_opencode(sandbox.read_text(OPENCODE_TARGET))
        self.assertNotIn("provider", composed, result.describe())
        self.assertNotIn("model", composed, result.describe())
        codex = tomllib.loads(sandbox.read_text(CODEX_TARGET))
        self.assertNotIn("model_providers", codex, result.describe())
        claude = json.loads(sandbox.read_text(CLAUDE_TARGET))
        env = claude.get("env", {})
        hosted = [key for key in env if key.startswith(HOST_ENV_PREFIX)]
        self.assertEqual(hosted, [], result.describe())

    def test_t0042_hostless_render_over_a_host_install_exits_2(self) -> None:
        """T-0042: a forgotten `--host` will not drop an installed host."""
        sandbox = self.sandbox()
        self.assertExit(sandbox.run(["setup", "render", "--host", "nixlab"]), 0)
        before = {target: sandbox.read_text(target) for target in TARGETS}
        result = sandbox.run(["setup", "render"])
        self.assertExit(result, 2)
        for target in TARGETS:
            self.assertEqual(
                sandbox.read_text(target),
                before[target],
                f"{target}\n{result.describe()}",
            )
            self.assertMissing(sandbox, target + BACKUP_SUFFIX, result)

    def test_t0043_explicit_host_none_downgrades(self) -> None:
        """T-0043: `--host none` deliberately drops the host section."""
        sandbox = self.sandbox()
        self.assertExit(sandbox.run(["setup", "render", "--host", "nixlab"]), 0)
        result = sandbox.run(["setup", "render", "--host", "none"])
        self.assertExit(result, 0)
        composed = parse_opencode(sandbox.read_text(OPENCODE_TARGET))
        self.assertNotIn("provider", composed, result.describe())
        for target in TARGETS:
            self.assertMissing(sandbox, target + BACKUP_SUFFIX, result)

    def test_t0044_check_on_an_installed_target_is_clean(self) -> None:
        """T-0044: `--check` after an install reports up to date and writes nothing."""
        sandbox = self.sandbox()
        self.assertExit(sandbox.run(["setup", "render", "--host", "nixlab"]), 0)
        before = sandbox.snapshot()
        result = sandbox.run(["setup", "render", "--host", "nixlab", "--check"])
        self.assertExit(result, 0)
        self.assertOnStdout("up to date", result)
        sandbox.assert_unchanged(before)

    def test_t0045_check_reports_drift(self) -> None:
        """T-0045: `--check` after a source edit exits 1 with a diff."""
        sandbox = self.sandbox()
        self.assertExit(sandbox.run(["setup", "render", "--host", "nixlab"]), 0)
        sandbox.write_text(
            OPENCODE_SOURCE,
            fixtures.drift_opencode_source(sandbox.read_text(OPENCODE_SOURCE)),
        )
        before = sandbox.snapshot()
        result = sandbox.run(["setup", "render", "--host", "nixlab", "--check"])
        self.assertExit(result, 1)
        self.assertOnStdout("drift", result)
        self.assertOnStdout("+++ composed opencode", result)
        sandbox.assert_unchanged(before)

    def test_t0046_dry_run_reports_drift_and_exits_0(self) -> None:
        """T-0046: `--dry-run` prints the same diff and exits 0."""
        sandbox = self.sandbox()
        self.assertExit(sandbox.run(["setup", "render", "--host", "nixlab"]), 0)
        sandbox.write_text(
            OPENCODE_SOURCE,
            fixtures.drift_opencode_source(sandbox.read_text(OPENCODE_SOURCE)),
        )
        before = sandbox.snapshot()
        result = sandbox.run(["setup", "render", "--host", "nixlab", "--dry-run"])
        self.assertExit(result, 0)
        self.assertOnStdout("would change", result)
        self.assertOnStdout("+++ composed opencode", result)
        sandbox.assert_unchanged(before)

    def test_t0047_diff_masks_credentials_the_install_keeps(self) -> None:
        """T-0047: a diff masks secret values; the installed file keeps them."""
        sandbox = self.sandbox()
        sandbox.write_text(SECRET_PROFILE, SECRET_PROFILE_BODY)
        dry = sandbox.run(["setup", "render", "--host", "sec", "--dry-run"])
        self.assertExit(dry, 0)
        self.assertOnStdout(MASKED_VALUE, dry)
        self.assertNotIn(SECRET_ONE, dry.stdout, dry.describe())
        self.assertNotIn(SECRET_TWO, dry.stdout, dry.describe())

        install = sandbox.run(["setup", "render", "--host", "sec"])
        self.assertExit(install, 0)
        installed = sandbox.read_text(CLAUDE_TARGET)
        self.assertIn(SECRET_ONE, installed, install.describe())
        self.assertIn(SECRET_TWO, installed, install.describe())

    def test_t0048_environment_references_expand_or_fail(self) -> None:
        """T-0048: `${NAME}` expands when set; unset or empty exits 2, no write."""
        sandbox = self.sandbox()
        sandbox.write_text(ENV_PROFILE, ENV_PROFILE_BODY)

        unset = sandbox.run(
            ["setup", "render", "--host", "env"], env={SECRET_URL: None}
        )
        self.assertExit(unset, 2)
        self.assertOnStderr("hosts/env.jsonc", unset)
        self.assertOnStderr("opencode.model", unset)
        self.assertOnStderr(SECRET_MODEL, unset)
        self.assertMissing(sandbox, OPENCODE_TARGET, unset)

        installed = sandbox.run(
            ["setup", "render", "--host", "env"],
            env={SECRET_MODEL: ENV_MODEL_VALUE, SECRET_URL: ENV_URL_VALUE},
        )
        self.assertExit(installed, 0)
        composed = sandbox.read_text(OPENCODE_TARGET)
        self.assertIn(ENV_MODEL_VALUE, composed, installed.describe())
        self.assertIn(ENV_URL_VALUE, composed, installed.describe())

        before = sandbox.snapshot()
        empty = sandbox.run(
            ["setup", "render", "--host", "env"],
            env={SECRET_MODEL: "", SECRET_URL: ENV_URL_VALUE},
        )
        self.assertExit(empty, 2)
        self.assertOnStderr(SECRET_MODEL, empty)
        sandbox.assert_unchanged(before)

    def test_t0049_unknown_host_key_exits_2(self) -> None:
        """T-0049: a host-profile key outside the schema is a compose error."""
        sandbox = self.sandbox()
        sandbox.write_text(BAD_PROFILE, BAD_PROFILE_BODY)
        result = sandbox.run(["setup", "render", "--host", "bad"])
        self.assertExit(result, 2)
        self.assertOnStderr("bogus", result)

    def test_t0050_broken_profile_writes_nothing(self) -> None:
        """T-0050: an unparseable host profile exits 2 and writes nothing."""
        sandbox = self.sandbox()
        sandbox.write_text(BROKEN_PROFILE, BROKEN_PROFILE_BODY)
        before = sandbox.snapshot()
        result = sandbox.run(["setup", "render", "--host", "broken"])
        self.assertExit(result, 2)
        sandbox.assert_unchanged(before)

    def test_t0051_broken_first_source_installs_nothing(self) -> None:
        """T-0051: a compose failure in the first tool writes no target."""
        sandbox = self.sandbox()
        sandbox.write_text(OPENCODE_SOURCE, CORRUPT_JSON)
        result = sandbox.run(["setup", "render", "--host", "nixlab"])
        self.assertExit(result, 2)
        for target in TARGETS:
            self.assertMissing(sandbox, target, result)

    def test_t0052_foreign_target_is_backed_up(self) -> None:
        """T-0052: a foreign regular target is renamed `.bak` before the write."""
        sandbox = self.sandbox()
        sandbox.write_text(CLAUDE_TARGET, FOREIGN_CLAUDE)
        result = sandbox.run(["setup", "render", "--host", "nixlab"])
        self.assertExit(result, 0)
        self.assertEqual(
            sandbox.read_text(CLAUDE_TARGET + BACKUP_SUFFIX),
            FOREIGN_CLAUDE,
            result.describe(),
        )
        claude = json.loads(sandbox.read_text(CLAUDE_TARGET))
        self.assertIn(CLAUDE_MARKER_KEY, claude, result.describe())

    def test_t0053_second_foreign_install_uses_the_next_backup(self) -> None:
        """T-0053: the next foreign install takes `.bak.1`, never reusing `.bak`."""
        sandbox = self.sandbox()
        sandbox.write_text(CLAUDE_TARGET, FOREIGN_CLAUDE)
        self.assertExit(sandbox.run(["setup", "render", "--host", "nixlab"]), 0)
        sandbox.write_text(CLAUDE_TARGET, FOREIGN_CLAUDE_AGAIN)
        result = sandbox.run(["setup", "render", "--host", "nixlab"])
        self.assertExit(result, 0)
        self.assertEqual(
            sandbox.read_text(CLAUDE_TARGET + BACKUP_SUFFIX),
            FOREIGN_CLAUDE,
            result.describe(),
        )
        self.assertEqual(
            sandbox.read_text(CLAUDE_TARGET + BACKUP_SUFFIX + ".1"),
            FOREIGN_CLAUDE_AGAIN,
            result.describe(),
        )

    def test_t0054_an_existing_backup_series_is_never_overwritten(self) -> None:
        """T-0054: with `.bak` and `.bak.1` taken, the new backup is `.bak.2`."""
        sandbox = self.sandbox()
        sandbox.write_text(CLAUDE_TARGET, FOREIGN_CLAUDE)
        sandbox.write_text(CLAUDE_TARGET + BACKUP_SUFFIX, OLDER_BACKUP)
        sandbox.write_text(CLAUDE_TARGET + BACKUP_SUFFIX + ".1", NEWER_BACKUP)
        result = sandbox.run(["setup", "render", "--host", "nixlab"])
        self.assertExit(result, 0)
        self.assertEqual(
            sandbox.read_text(CLAUDE_TARGET + BACKUP_SUFFIX + ".2"),
            FOREIGN_CLAUDE,
            result.describe(),
        )
        self.assertEqual(
            sandbox.read_text(CLAUDE_TARGET + BACKUP_SUFFIX),
            OLDER_BACKUP,
            result.describe(),
        )
        self.assertEqual(
            sandbox.read_text(CLAUDE_TARGET + BACKUP_SUFFIX + ".1"),
            NEWER_BACKUP,
            result.describe(),
        )

    def test_t0055_symlink_target_is_replaced_and_its_referent_kept(self) -> None:
        """T-0055: a symlink target becomes a file; the referent is untouched."""
        sandbox = self.sandbox()
        sandbox.write_text(ELSEWHERE, ELSEWHERE_BODY)
        sandbox.symlink(CLAUDE_TARGET, str(sandbox.path(ELSEWHERE)))
        result = sandbox.run(["setup", "render", "--host", "nixlab"])
        self.assertExit(result, 0)
        self.assertEqual(
            sandbox.snapshot()[CLAUDE_TARGET].kind, "file", result.describe()
        )
        self.assertEqual(
            sandbox.read_text(ELSEWHERE), ELSEWHERE_BODY, result.describe()
        )
        self.assertMissing(sandbox, CLAUDE_TARGET + BACKUP_SUFFIX, result)
        claude = json.loads(sandbox.read_text(CLAUDE_TARGET))
        self.assertIn(CLAUDE_MARKER_KEY, claude, result.describe())

    def test_t0056_failed_verification_blocks_the_install(self) -> None:
        """T-0056: a non-zero verification exit writes no target and no backup."""
        sandbox = self.sandbox(env={"FAKE_OPENCODE_MODE": "fail"})
        result = sandbox.run(
            ["setup", "render", "--host", "nixlab"],
            env={"FAKE_OPENCODE_LOG": str(sandbox.path(OPENCODE_LOG))},
        )
        self.assertExit(result, 2)
        self.assertEqual(
            sandbox.read_text(OPENCODE_LOG).splitlines(),
            [VERIFY_ARGV],
            result.describe(),
        )
        for target in TARGETS:
            self.assertMissing(sandbox, target, result)
            self.assertMissing(sandbox, target + BACKUP_SUFFIX, result)

    def test_t0057_unreadable_config_blocks_the_install(self) -> None:
        """T-0057: a config path missing from stdout fails verification."""
        sandbox = self.sandbox(env={"FAKE_OPENCODE_MODE": "noread"})
        result = sandbox.run(
            ["setup", "render", "--host", "nixlab"],
            env={"FAKE_OPENCODE_LOG": str(sandbox.path(OPENCODE_LOG))},
        )
        self.assertExit(result, 2)
        self.assertEqual(
            sandbox.read_text(OPENCODE_LOG).splitlines(),
            [VERIFY_ARGV],
            result.describe(),
        )
        self.assertOnStderr("did not load", result)
        self.assertMissing(sandbox, OPENCODE_TARGET, result)

    def test_t0058_invalid_diagnostic_blocks_the_install(self) -> None:
        """T-0058: a `kind=invalid` diagnostic fails verification."""
        sandbox = self.sandbox(env={"FAKE_OPENCODE_MODE": "invalid"})
        result = sandbox.run(
            ["setup", "render", "--host", "nixlab"],
            env={"FAKE_OPENCODE_LOG": str(sandbox.path(OPENCODE_LOG))},
        )
        self.assertExit(result, 2)
        self.assertEqual(
            sandbox.read_text(OPENCODE_LOG).splitlines(),
            [VERIFY_ARGV],
            result.describe(),
        )
        self.assertOnStderr("rejected part of the composed config", result)
        self.assertMissing(sandbox, OPENCODE_TARGET, result)

    def test_t0059_unsupported_diagnostic_still_installs(self) -> None:
        """T-0059: a `kind=unsupported` diagnostic is not a rejection."""
        sandbox = self.sandbox(env={"FAKE_OPENCODE_MODE": "unsupported"})
        result = sandbox.run(
            ["setup", "render", "--host", "nixlab"],
            env={"FAKE_OPENCODE_LOG": str(sandbox.path(OPENCODE_LOG))},
        )
        self.assertExit(result, 0)
        self.assertEqual(
            sandbox.read_text(OPENCODE_LOG).splitlines(),
            [VERIFY_ARGV],
            result.describe(),
        )
        for target in TARGETS:
            self.assertExists(sandbox, target, result)

    def test_t0060_missing_opencode_warns_and_installs(self) -> None:
        """T-0060: with no binary on PATH the config is installed unverified."""
        sandbox = self.sandbox(fakes=("ollama",))
        result = sandbox.run(
            ["setup", "render", "--host", "nixlab"],
            env={"FAKE_OPENCODE_LOG": str(sandbox.path(OPENCODE_LOG))},
        )
        self.assertExit(result, 0)
        self.assertOnStderr("not verified", result)
        self.assertMissing(sandbox, OPENCODE_LOG, result)
        for target in TARGETS:
            self.assertExists(sandbox, target, result)

    def test_t0061_second_render_changes_nothing(self) -> None:
        """T-0061: a second identical render exits 0 and touches no mtime."""
        sandbox = self.sandbox()
        self.assertExit(sandbox.run(["setup", "render", "--host", "nixlab"]), 0)
        before = sandbox.snapshot()
        result = sandbox.run(["setup", "render", "--host", "nixlab"])
        self.assertExit(result, 0)
        sandbox.assert_unchanged(before)

    def test_t0062_one_tool_writes_one_target(self) -> None:
        """T-0062: `render … codex` writes only the codex target."""
        sandbox = self.sandbox()
        result = sandbox.run(["render", "--host", "nixlab", "codex"])
        self.assertExit(result, 0)
        self.assertExists(sandbox, CODEX_TARGET, result)
        self.assertMissing(sandbox, OPENCODE_TARGET, result)
        self.assertMissing(sandbox, CLAUDE_TARGET, result)

    def test_t0063_print_target_and_print_marker(self) -> None:
        """T-0063: `--print-target` and `--print-marker` name the path and marker."""
        sandbox = self.sandbox()
        target = sandbox.run(["render", "--print-target", "claude"])
        self.assertExit(target, 0)
        self.assertOnStdout(str(sandbox.path(CLAUDE_TARGET)), target)
        self.assertMissing(sandbox, CLAUDE_TARGET, target)

        marker = sandbox.run(["render", "--print-marker", "claude"])
        self.assertExit(marker, 0)
        self.assertOnStdout(CLAUDE_MARKER_KEY, marker)
        self.assertOnStdout("scripts/render-configs.py", marker)

    def test_t0064_verify_alone_installs_nothing(self) -> None:
        """T-0064: `--verify` alone reports `verified` and writes nothing."""
        sandbox = self.sandbox()
        self.assertExit(sandbox.run(["setup", "render", "--host", "nixlab"]), 0)
        sandbox.write_text(
            OPENCODE_SOURCE,
            fixtures.drift_opencode_source(sandbox.read_text(OPENCODE_SOURCE)),
        )
        before = sandbox.snapshot()
        result = sandbox.run(["render", "--host", "nixlab", "--verify"])
        self.assertExit(result, 0)
        self.assertOnStdout("verified", result)
        sandbox.assert_unchanged(before)

    def test_t0065_bad_tool_and_bad_host_exit_2(self) -> None:
        """T-0065: an unknown tool, and an unknown host, are compose errors."""
        sandbox = self.sandbox()
        tool = sandbox.run(["render", "bogus"])
        self.assertExit(tool, 2)
        self.assertTrue(tool.stderr.strip(), tool.describe())
        host = sandbox.run(["render", "--host", "nope"])
        self.assertExit(host, 2)
        self.assertTrue(host.stderr.strip(), host.describe())

    def test_t0066_broken_second_source_keeps_the_first_target(self) -> None:
        """T-0066: a failure in the second tool leaves the first install in place."""
        sandbox = self.sandbox()
        sandbox.write_text(CLAUDE_SOURCE, CORRUPT_JSON)
        result = sandbox.run(["setup", "render", "--host", "nixlab"])
        self.assertExit(result, 2)
        self.assertExists(sandbox, OPENCODE_TARGET, result)
        self.assertMissing(sandbox, CLAUDE_TARGET, result)
        self.assertMissing(sandbox, CODEX_TARGET, result)

    def test_t0067_verify_needs_the_opencode_target(self) -> None:
        """T-0067: `--verify` naming another tool alone is a compose error."""
        result = self.sandbox().run(
            ["render", "--host", "nixlab", "--verify", "claude"]
        )
        self.assertExit(result, 2)

    def test_t0068_foreign_target_is_overwritten_without_a_backup(self) -> None:
        """T-0068: without `--backup-if-foreign` the foreign target is replaced."""
        sandbox = self.sandbox()
        sandbox.write_text(CODEX_TARGET, FOREIGN_CODEX)
        result = sandbox.run(["render", "--host", "nixlab", "codex"])
        self.assertExit(result, 0)
        self.assertMissing(sandbox, CODEX_TARGET + BACKUP_SUFFIX, result)
        codex = tomllib.loads(sandbox.read_text(CODEX_TARGET))
        self.assertNotIn("own_setting", codex, result.describe())
        self.assertIn("model_providers", codex, result.describe())

    def test_t0069_explicit_repo_matches_the_default(self) -> None:
        """T-0069: `--repo <sb>/repo` renders the same bytes as the default."""
        explicit = self.sandbox()
        default = self.sandbox()
        repo = str(explicit.path("repo"))
        first = explicit.run(
            ["render", "--repo", repo, "--host", "nixlab", "codex"]
        )
        second = default.run(["render", "--host", "nixlab", "codex"])
        self.assertExit(first, 0)
        self.assertExit(second, 0)
        self.assertEqual(
            explicit.read_text(CODEX_TARGET),
            default.read_text(CODEX_TARGET),
            first.describe(),
        )
