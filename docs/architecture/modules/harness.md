# MOD-0001 — sandbox harness

**Purpose:** create an isolated copy of the repository and a closed environment,
run the real scripts inside it, and prove what they did and did not touch.

**Must not do:** decide what a case asserts, know any command name of the
scripts under test, or modify the real repository or the real `HOME`.

**Dependencies:** stdlib only (`os`, `pathlib`, `shutil`, `subprocess`,
`tempfile`, `hashlib`, `json`, `stat`). Direction: cases → harness; harness
never imports a case module.

**State owned:** one sandbox directory per instance, removed in `close()`.

**Visibility:** public — every test module imports it.

## PROVIDES

### HarnessError

    class HarnessError(Exception)

| Field | Content |
| --- | --- |
| Purpose | a guard refused to run a command, or a requested fake is missing |
| Meaning | the sandbox is not safe or not ready; the case fails without running anything |

### Sandbox.create

    @classmethod
    def create(cls, fakes: Sequence[str] = ("ollama", "opencode"),
               env: Mapping[str, str] | None = None) -> "Sandbox"

| Field | Content |
| --- | --- |
| Purpose | build the sandbox tree described in `architecture/data-model.md` |
| Parameters | `fakes`: names from `{"ollama", "opencode"}` to install into `<sb>/bin`; `env`: extra environment entries |
| Returns | a ready `Sandbox` |
| Preconditions | the repository root is found from `tests/__file__`; the fakes exist in `tests/fakes/`; every tool in A-5 resolves on the host |
| Postconditions | a marker file `.sandbox` exists at the root; `repo/` is a working-tree copy, excluding root-level `.git`, `.claude`, `.codex`, `.omx`, `docs`, `tests`, and every `__pycache__` directory at any depth — a nested `docs` or `skills/docs` is kept; `home/`, `bin/`, `tools/`, `tmp/` exist; a fake not named in `fakes` is absent from `bin/` |
| Side effects | creates exactly one temporary directory |
| Context | single-threaded, called in `setUp` |
| Timing | under 100 ms for the 122-file tree |

### Sandbox.run

    def run(self, argv: Sequence[str], *, env: Mapping[str, str] | None = None,
            timeout: float = 60.0) -> RunResult

| Field | Content |
| --- | --- |
| Purpose | run one of the subject entry points inside the sandbox |
| Parameters | `argv`: program key first, then its arguments — `["setup", "render", "--host", "nixlab"]`, `["render", "--host", "nixlab", "codex"]`, `["sync", "audit"]`, `["bash", "-n", "setup.sh"]`; `env`: per-run overrides merged over the sandbox env, value `None` removes a key; `timeout` in seconds |
| Returns | `RunResult(argv, cwd, returncode, stdout, stderr)`; a timeout raises `HarnessError` |
| Preconditions | every guard in Invariants passes |
| Postconditions | process exited; no process left behind; logs under `<sb>/` updated by the fakes |
| Side effects | runs a child process with the closed environment |
| Context | synchronous; may be called many times per case |
| Timing | each command under 2 s |
| Program selection | `argv[0]` is `"setup"` → `bash setup.sh …`; `"render"` → `python3 scripts/render-configs.py …`; `"sync"` → `python3 scripts/sync-agents.py …`; `"bash"` → `bash …` verbatim. Any other value raises `HarnessError`. |

### Sandbox.snapshot

    def snapshot(self) -> dict[str, Entry]

| Field | Content |
| --- | --- |
| Purpose | capture the full sandbox tree for change comparison |
| Parameters | none |
| Returns | path (relative to `<sb>`) → `Entry(kind, mode, size, mtime_ns, digest, link)` for every entry under `home/`, `repo/`, `bin/`, and `custom_llm/` below the directory itself. `tmp/`, the fake logs, and `env.json` are excluded: the verifier creates and removes scratch trees under `tmp/` on every run. |
| Preconditions | none |
| Postconditions | tree not modified |
| Context | reads `lstat`, no symlink following |

### Sandbox.assert_unchanged

    def assert_unchanged(self, before: dict[str, Entry], *, within: str = "") -> None

| Field | Content |
| --- | --- |
| Purpose | assert no entry was created, removed, or altered relative to `before` |
| Parameters | `before`: result of `snapshot()`; `within`: optional path prefix to narrow the comparison |
| Returns | `None`, or raises `AssertionError` listing up to 20 changed paths with the differing fields |
| Preconditions | `before` was taken inside this sandbox |
| Postconditions | failure message names the sandbox path |

### Sandbox.path

    def path(self, relpath: str) -> Path

| Field | Content |
| --- | --- |
| Purpose | resolve a sandbox-relative path for arranging fixtures and reading results |
| Returns | `<sb>/<relpath>` |
| Preconditions | `realpath` of the path, and of its nearest existing parent, is inside `realpath(<sb>)` (else `HarnessError`). A lexical check is not enough: a fixture symlink inside the sandbox must not carry a write out of it. |

### Sandbox.exists

    def exists(self, relpath: str) -> bool

| Field | Content |
| --- | --- |
| Purpose | test for an entry without opening it |
| Returns | true for a file, directory, or symlink (a broken link counts) |
| Preconditions | as `path()` |

### Sandbox.sanction_host_fake

    def sanction_host_fake(self, name: str, binary: str) -> None

| Field | Content |
| --- | --- |
| Purpose | the single sanctioned exception to invariants 3 and 4, used only by T-0150 |
| Parameters | `name`: `"opencode"`; `binary`: the host binary found by `shutil.which` |
| Returns | `None` |
| Preconditions | `os.environ["RUN_REAL_VERIFY"] == "1"`, else `HarnessError`; the binary is a regular file |
| Postconditions | `<sb>/bin/<name>` is a symlink to `binary`; the directory holding the resolved binary is appended to the sanctioned `PATH` entries; invariant 4 is waived for that one name |
| Side effects | later `run()` calls of this sandbox accept those two host entries and nothing else |

### Sandbox.read_text, Sandbox.write_text, Sandbox.append_text

    def read_text(self, relpath: str) -> str
    def write_text(self, relpath: str, text: str) -> None
    def append_text(self, relpath: str, text: str) -> None

| Field | Content |
| --- | --- |
| Purpose | fixture arrangement and result reading; creates parent directories on write |
| Preconditions | resolved path is inside `<sb>` |
| Postconditions | writes are UTF-8 with LF endings |

### Sandbox.symlink, Sandbox.readlink, Sandbox.remove, Sandbox.chmod, Sandbox.set_mtime

    def symlink(self, relpath: str, target: str) -> None
    def readlink(self, relpath: str) -> str
    def remove(self, relpath: str) -> None
    def chmod(self, relpath: str, mode: int) -> None
    def set_mtime(self, relpath: str, seconds: float) -> None

| Field | Content |
| --- | --- |
| Purpose | the remaining fixture operations cases need: a symlink at a destination (T-0055, T-0076, T-0078), a removed source dir (T-0089), a link-target assertion (T-0072), the snapshot self-test (T-0007) |
| Parameters | `relpath` inside `<sb>`; `target` stored verbatim in the link; `mode` permission bits; `seconds` epoch seconds |
| Returns | `readlink` returns the stored link text; others `None` |
| Preconditions | path is inside `<sb>` (else `HarnessError`); `remove` uses `shutil.rmtree` for a directory, `unlink` for a link or file |
| Postconditions | no symlink is followed by `remove`, `chmod`, or `set_mtime` |

### Sandbox.env

    def env(self) -> dict[str, str]

Returns the child environment; a case may mutate the returned copy and pass it
to `run(env=...)` or re-create the sandbox with it.

### Sandbox.close

    def close(self, keep: bool = False) -> None

| Field | Content |
| --- | --- |
| Purpose | remove the sandbox, or keep it and print its path when `keep` is true |
| Parameters | `keep`: the case cleanup passes `True` only when `KEEP_SANDBOX=1` is set and the case failed (REQ-TEST-019) |
| Preconditions | before removing, `<sb>/.sandbox` exists; an existing root without the marker is refused with `HarnessError` |
| Postconditions | idempotent; a root that no longer exists returns without error |

### SandboxTestCase

    class SandboxTestCase(unittest.TestCase)
    def sandbox(self, fakes=("ollama", "opencode"), env=None) -> Sandbox
    def assertExit(self, result, expected) -> None
    def assertInResult(self, needle, result) -> None
    def assertOnStdout(self, needle, result) -> None
    def assertOnStderr(self, needle, result) -> None
    def assertExists(self, sandbox, relpath, result) -> None
    def assertMissing(self, sandbox, relpath, result) -> None

| Field | Content |
| --- | --- |
| Purpose | the base every case module uses: one sandbox per case, registered for teardown, and assertions that carry diagnostics |
| `sandbox` | creates a `Sandbox` and registers `close(keep=...)`; keeps it only when `KEEP_SANDBOX=1` and this case failed, including a failure inside `subTest` |
| `assertExit`, `assertInResult`, `assertOnStdout`, `assertOnStderr`, `assertExists`, `assertMissing` | assert with `RunResult.describe()` (argv, cwd, exit code, stdout, stderr) as the failure message (REQ-TEST-019) |
| Context | single-threaded, one instance per case |

## REQUIRES

- `tests/fakes/ollama`, `tests/fakes/opencode` as files (MOD-0002 provides
  them). The harness copies them and sets 0755.
- Host executables listed in A-5, resolved by name.

## OWNS

- The temporary directory and every path under it.
- The closed environment table in `architecture/data-model.md`.
- The `snapshot()` comparison logic.

## INVARIANTS

Every `run()` asserts before spawning:

1. `Path(env["HOME"]).resolve()` is under `<sb>` and is not the caller's home.
2. `cwd.resolve()` is under `<sb>/repo`.
3. `PATH` is `<sb>/bin:<sb>/tools` and no inherited entry follows — except the
   one directory added by `sanction_host_fake()`.
4. For each name in `{"ollama", "opencode"}`, the `PATH` entry that resolves the
   name is under `<sb>/bin` or the name is absent — never an entry from the host.
   A fake in `<sb>/bin` must itself resolve inside `<sb>/bin`, except the one
   sanctioned symlink that the opt-in real-verify case (T-0150) places there.
5. `TMPDIR` is `<sb>/tmp`.

A violation raises `HarnessError` before the child starts; it is never a
skippable failure.

## ERRORS

| Condition | Result |
| --- | --- |
| guard 1–5 violated | `HarnessError` with the violating value and the expected sandbox prefix |
| `sanction_host_fake()` without `RUN_REAL_VERIFY=1` | `HarnessError` |
| `close()` on a root with no `.sandbox` marker | `HarnessError`; the root is not removed |
| requested fake missing from `tests/fakes/` | `HarnessError` at `create()` |
| an A-5 tool missing on the host | `HarnessError` at `create()` naming the tool |
| `path()`/`read_text()`/`write_text()` escapes the sandbox | `HarnessError` |
| `run()` exceeds `timeout` | `HarnessError`; the child process group is killed |
| assertion fails | `AssertionError` with argv, cwd, exit code, stdout, stderr, sandbox path |

## CONCURRENCY

None. Cases run serially; the harness is not shared between cases.

## RESOURCES

One temporary directory (the repo copy plus fakes), removed on success and on
failure unless `KEEP_SANDBOX=1`. No global state.

## VERIFICATION

| Clause | Proof | Test |
| --- | --- | --- |
| Guards reject a real home and a host PATH entry | host case | T-0005, T-0006 |
| Copy reflects the working tree, excludes `.git`, `__pycache__` | host case | T-0004 |
| `run()` captures exit code, stdout, stderr | host case | T-0008 |
| `snapshot()` detects a changed byte, mode, mtime, new or removed path | host case | T-0007 |
| Fixture writes cannot escape the sandbox | host case | T-0006 |
| The sandbox removes itself, and refuses an unowned root | host case | T-0009, plus no `cw-test-*` left after the suite |
| A fixture symlink cannot carry a write out of the sandbox | host case | T-0006 |
| `sanction_host_fake()` needs the opt-in and adds one directory | host case | T-0006, T-0150 |
