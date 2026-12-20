# ADR-0002 — stdlib `unittest`, no pytest

## Decision

The suite uses only `unittest` from the standard library. Run with
`python3 -m unittest discover tests`.

## Why

- The repository advertises "no build step" and no dependencies
  (`README.md:310-315`). A test suite that needs `pip install pytest` is the
  project's first dependency.
- `unittest` covers what this suite needs: `setUp`/`tearDown` for the sandbox,
  `subTest` for table-driven cases, `assertEqual`/`assertIn`/`assertRaises`
  with useful diffs.
- Python 3.11+ is already required by `scripts/render-configs.py` (`tomllib`),
  so running `python3 -m unittest` needs nothing new.

## Alternatives rejected

| Alternative | Why not |
| --- | --- |
| pytest | Better fixtures and `tmp_path`, but a dev dependency for a repo that has none, and no feature the suite cannot do without. |
| `bats` / shell test framework | Tests the shell only, still needs Python-side assertions for TOML/JSON, and another install. |
| `shunit2` | Same, and less familiar to the maintainer. |

## Consequences

- Table cases use `for case in cases: with self.subTest(...)`.
- Per-case sandboxes are created in `setUp` or a helper `with self.sandbox(...)`
  context manager, not through fixture injection.
- Exit status of `python3 -m unittest discover tests` is the CI gate when CI
  exists; today it is the gate before `setup.sh link`.
