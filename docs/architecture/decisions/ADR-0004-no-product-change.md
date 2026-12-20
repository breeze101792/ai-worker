# ADR-0004 — No change to the scripts under test

## Decision

`setup.sh`, `scripts/render-configs.py`, and `scripts/sync-agents.py` are not
edited by this work. The suite tests the tree as it stands.

## Why

- The ask is "make sure we didn't break anything before applying it to the real
  environment". A test hook added to the product is itself new untested surface
  and can change behavior (an extra flag in `argparse`, a new environment read).
- The sandbox approach (ADR-0003) and the path-derived `REPO_ROOT` in
  `sync-agents.py:65-69` already give full isolation.
- `render-configs.py` already accepts `--repo`; the suite does not need it
  because it runs inside the copied tree.

## Alternatives rejected

| Alternative | Why not |
| --- | --- |
| Add `--repo` to `sync-agents.py` | Would only exist for tests. The copy already resolves to the right directory. |
| Monkeypatch module globals in-process | Requires importing the script, contradicting black-box. |
| Add a `setup.sh selftest` verb | Couples the product CLI to tests and expands `usage()` and the parse grammar. |

## Consequences

- Tests that change the fixtures (a foreign file, a drifted mirror) mutate the
  copy under `<sb>/repo`, never the checked-in tree.
- If a future refactor renames a script, the tests fail until updated; that is
  intended — the entry points are the contract.
