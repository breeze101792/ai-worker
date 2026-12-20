"""Cases H — bash 3.2 compatibility (T-0140…T-0143).

These are the one sanctioned read of the checked-in `setup.sh`, outside the
sandbox rule (`docs/architecture/overview.md`); the read goes through
`compat.py`, handed the repository root the harness resolved.
"""

from __future__ import annotations

from tests import compat, harness

SHEBANG = "#!/usr/bin/env bash"
COMMENT_FIXTURE = "# declare -A x\nmapfile\n"
NUMBERED_FIXTURE = "echo ok\necho ok\nreadarray -t rows\n"
QUOTED_FIXTURE = 'echo "mapfile"\n'
FALLTHROUGH_BOTH = "case $x in\n  a) echo a ;;&\nesac\n"
FALLTHROUGH_ONE = "case $x in\n  a) echo a ;&\nesac\n"
NEGATED_VARIABLE = "if [[ -v name ]]; then :; fi\n"

# One fixture per MOD-0003 rule: (construct, fixture, expected line). The
# construct is the label `compat.violations()` reports, which is the rule table's
# `Construct` name.
RULE_FIXTURES = (
    ("associative array", "declare -A table\n", 1),
    ("mapfile", "mapfile -t lines\n", 1),
    ("readarray", "readarray -t lines < /dev/null\n", 1),
    ("`[[ -v ]]`", NEGATED_VARIABLE, 1),
    ("case modification", 'echo "${name,,}"\n', 1),
    ("case modification", 'echo "${name^^}"\n', 1),
    ("`;;&` / `;&` fallthrough", FALLTHROUGH_BOTH, 2),
    ("`;;&` / `;&` fallthrough", FALLTHROUGH_ONE, 2),
    ("`|&` pipe", "true |& cat\n", 1),
    ("nameref", "declare -n alias=target\n", 1),
    ("fractional read -t", "read -s -n 1 -r -t 0.5 key\n", 1),
    ("fractional read -t", "read -t .5 key\n", 1),
    ("realpath", "root=$(realpath ./scripts)\n", 1),
)


class CompatCases(harness.SandboxTestCase):
    def test_t0140_setup_sh_parses(self) -> None:
        """T-0140: `bash -n setup.sh` accepts the script."""
        sandbox = self.sandbox(fakes=())
        result = sandbox.run(["bash", "-n", "setup.sh"])
        self.assertExit(result, 0)

    def test_t0141_the_shipped_script_uses_no_bash4_construct(self) -> None:
        """T-0141: the checked-in `setup.sh` produces no finding."""
        findings = compat.violations(compat.read_checked_in(harness.REPO_ROOT))
        self.assertEqual(findings, [])

    def test_t0142_each_rule_matches_its_fixture_and_skips_comments(self) -> None:
        """T-0142: every rule fires on its fixture; a comment line never does."""
        self.assertEqual(compat.violations(""), [])
        labels = {label for label, _ in compat.RULES}
        self.assertEqual(
            {construct for construct, _, _ in RULE_FIXTURES}, labels
        )
        for construct, fixture, line in RULE_FIXTURES:
            with self.subTest(rule=construct, fixture=fixture.strip()):
                findings = compat.violations(fixture)
                self.assertEqual(len(findings), 1, findings)
                self.assertTrue(findings[0].startswith(f"{line}: "), findings)
                self.assertIn(construct, findings[0])

        comment = compat.violations(COMMENT_FIXTURE)
        self.assertEqual(len(comment), 1, comment)
        self.assertTrue(comment[0].startswith("2: "), comment)

        numbered = compat.violations(NUMBERED_FIXTURE)
        self.assertEqual(len(numbered), 1, numbered)
        self.assertTrue(numbered[0].startswith("3: "), numbered)

        quoted = compat.violations(QUOTED_FIXTURE)
        self.assertEqual(len(quoted), 1, quoted)
        self.assertIn("mapfile", quoted[0])

    def test_t0143_the_script_shebang_is_env_bash(self) -> None:
        """T-0143: line 1 is the portable bash shebang."""
        first = compat.read_checked_in(harness.REPO_ROOT).split("\n", 1)[0]
        self.assertEqual(first, SHEBANG)
