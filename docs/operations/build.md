# Build and run

No build step. The subject is run from the working tree.

## Prerequisites

- `python3` 3.11 or newer (stdlib `tomllib`, `unittest`).
- `bash` 3.2 or newer on the host.
- System tools A-5: `basename`, `dirname`, `readlink`, `mkdir`, `rm`, `mv`,
  `ln`, `cat` (`bash` and `python3` themselves).
- No third-party Python package. No network.

## Commands

```bash
# everything
python3 -m unittest discover tests

# one module or one case
python3 -m unittest tests.test_render
python3 -m unittest tests.test_render.TestRender.test_check_reports_drift

# keep the sandbox of a failing case and print its path
KEEP_SANDBOX=1 python3 -m unittest discover tests

# include the real opencode verify case (needs opencode on the host PATH)
RUN_REAL_VERIFY=1 python3 -m unittest tests.test_all
```

Exact test class and method names are chosen by the implementer; the module
files are fixed in `architecture/overview.md`.

## Preflight before touching the real environment

```bash
python3 -m unittest discover tests                 # suite green
bash setup.sh render --host <host> --check         # exit 0, or 1 to inspect the diff
bash setup.sh link opencode,claude,codex --host <host> --dry-run
# only then, the real apply
bash setup.sh link opencode,claude,codex --host <host>
```

A red suite stops here. Exit 2 from `--check` means compose/validate/verify
failed: do not apply.

## Runtime budget

Whole suite under 60 s on a laptop; one case is a tree copy plus one or more
process spawns. No case waits on a timer or the network.
