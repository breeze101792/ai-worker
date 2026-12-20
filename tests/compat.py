"""MOD-0003 — static check for bash-4-or-newer constructs.

`setup.sh` and `scripts/setup-ui.sh` must run on the system bash 3.2 of macOS
(`README.md:183-185`). This
module holds the documented rule table and one pure function over file text; it
does not parse bash and does not claim the script is otherwise correct.

See `docs/architecture/modules/bash32-lint.md`. The rule labels are the
`Construct` names of that document's table.

Public names: `RULES`, `violations()`, `SETUP_SH`, `UI_SH`, `read_checked_in()`.
"""

from __future__ import annotations

import os
import re

# The checked-in scripts this check targets, relative to the repository root the
# caller passes in. Reading is the caller's file access, not this module's.
SETUP_SH = "setup.sh"
UI_SH = "scripts/setup-ui.sh"

# One row per banned construct: (label, compiled pattern). The labels are the
# `Construct` column of the MOD-0003 table. A construct with no evidence of use
# may be dropped if it ever fires falsely.
RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("associative array", re.compile(r"declare\s+-[a-zA-Z]*A")),
    ("mapfile", re.compile(r"\bmapfile\b")),
    ("readarray", re.compile(r"\breadarray\b")),
    ("`[[ -v ]]`", re.compile(r"\[\[\s*-v\s")),
    ("case modification", re.compile(r"\$\{[A-Za-z_][A-Za-z0-9_]*\,{2}")),
    ("case modification", re.compile(r"\$\{[A-Za-z_][A-Za-z0-9_]*\^{2}")),
    ("`;;&` / `;&` fallthrough", re.compile(r";;?&[ \t]*$")),
    ("`|&` pipe", re.compile(r"\|&")),
    ("nameref", re.compile(r"declare\s+-[a-zA-Z]*n")),
    # bash 3.2 accepts an integer `-t` only (MOD-0004, ADR-0006).
    ("fractional read -t", re.compile(r"\bread\b[^;|]*\s-t\s+[0-9]*\.[0-9]")),
    # `realpath` is not on macOS by default, so a script that must run there
    # cannot call it (MOD-0004: paths come from `cd` + `pwd`).
    ("realpath", re.compile(r"\brealpath\b")),
)

COMMENT_PREFIX = "#"


def violations(text: str) -> list[str]:
    """Return one `"<line>: <construct>"` message per banned construct found."""
    findings: list[str] = []
    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.lstrip()
        if stripped.startswith(COMMENT_PREFIX):
            continue
        for label, pattern in RULES:
            if pattern.search(line):
                findings.append(f"{number}: {label}")
    return findings


def read_checked_in(repo_root, name: str = SETUP_SH) -> str:
    """Read one checked-in file as text; the static cases' only file access.

    `repo_root` is the repository root the caller resolved (`harness.REPO_ROOT`),
    so this module keeps no opinion about where the repository is.
    """
    with open(os.path.join(repo_root, name), encoding="utf-8") as handle:
        return handle.read()
