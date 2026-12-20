# MOD-0003 — bash 3.2 construct check

**Purpose:** enforce the shell-compatibility rule of `README.md:183-185` —
`setup.sh` must run on the system bash 3.2 of macOS — without a macOS runner.

**Must not do:** parse bash, execute anything, or claim the script is
otherwise correct. It checks for named constructs only; `bash -n` covers syntax
elsewhere.

**Dependencies:** stdlib `re` only.

**State owned:** the rule table.

**Visibility:** public — `test_compat.py` calls it.

## PROVIDES

### SETUP_SH

    SETUP_SH = "setup.sh"
    UI_SH = "scripts/setup-ui.sh"

The file names the rule check applies to. `UI_SH` was added with MOD-0004;
`setup.sh ui` runs on the same bash 3.2 as `setup.sh`.

### RULES

    RULES: tuple[tuple[str, re.Pattern[str]], ...]

The table below, in order. The `Construct` column is the canonical label;
`violations()` messages quote it, and the self-test compares the labels.

### read_checked_in

    def read_checked_in(repo_root: Path, name: str = SETUP_SH) -> str

| Field | Content |
| --- | --- |
| Purpose | read the checked-in script for the static check, without the case opening it |
| Parameters | `repo_root`: the repository root; `name`: file name, default `SETUP_SH` |
| Returns | file text, UTF-8 |
| Preconditions | `repo_root / name` is a file |
| Postconditions | read-only; nothing else is touched |
| Context | host-side, synchronous |

### violations

    def violations(text: str) -> list[str]

| Field | Content |
| --- | --- |
| Purpose | find banned bash-4-or-newer constructs in shell source text |
| Parameters | `text`: file contents |
| Returns | one message per matching line, `"<line>: <construct>"`; empty list when clean |
| Preconditions | none |
| Postconditions | pure; no file access |
| Context | host-side, synchronous |

### Rule table

`README.md:183-185` names three examples (`declare -A`, `mapfile`,
`[[ -v ]]`) and says "keep it that way"; the table below covers the bash 4+
class those three belong to. A construct with no evidence of use may be dropped
if it ever fires falsely.

| Construct | Regex | Why banned |
| --- | --- | --- |
| associative array | `declare\s+-[a-zA-Z]*A` | bash 4.0 |
| mapfile | `\bmapfile\b` | bash 4.0 |
| readarray | `\breadarray\b` | bash 4.0 |
| `[[ -v ]]` | `\[\[\s*-v\s` | bash 4.2 |
| case modification | `\$\{[A-Za-z_][A-Za-z0-9_]*,,` and `\$\{[A-Za-z_][A-Za-z0-9_]*\^\^` | bash 4.0 |
| `;;&` / `;&` fallthrough | `;;&` and `;&` at end of line | bash 4.0 |
| `\|&` pipe | `[\|]&` | bash 4.0 |
| nameref | `declare\s+-[a-zA-Z]*n` | bash 4.3 |
| fractional `read -t` | `\bread\b[^;|]*\s-t\s+[0-9]*\.[0-9]` | bash 3.2 rejects it |
| `realpath` | `\brealpath\b` | absent on macOS by default |

Lines whose first non-blank character is `#` are skipped, so a comment that
names a banned construct does not fail. A match inside a quoted string still
counts: `setup.sh` has no reason to spell one.

## REQUIRES

None.

## OWNS

The rule table above. Adding a construct means adding a row here and a fixture
in T-0142.

## INVARIANTS

1. `violations("")` is `[]`.
2. A comment line never produces a finding.
3. Line numbers are 1-based.

## ERRORS

None. The function returns findings; the caller decides the assertion.

## CONCURRENCY

None; pure function.

## RESOURCES

Linear in file size; a few hundred kilobytes of regex scans.

## VERIFICATION

| Clause | Proof | Test |
| --- | --- | --- |
| Clean file returns no findings | host case | T-0141 |
| Each rule matches its fixture and ignores a comment | host case | T-0142 |
| `setup.sh` as shipped is clean | host case | T-0141 |
| `scripts/setup-ui.sh` as shipped is clean | host case | T-0168 |
| `bash -n setup.sh` exits 0 | host case | T-0140 |
