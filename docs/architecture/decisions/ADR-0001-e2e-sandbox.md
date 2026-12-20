# ADR-0001 — End-to-end black-box tests in a sandbox

## Decision

Test the three scripts as black boxes: run the real entry points in a throwaway
copy of the repository with a throwaway `HOME`, and assert exit codes, output
and the resulting file tree. No unit tests of internal functions.

## Why

- The user's goal is to know nothing broke **before applying the change to the
  real environment**. That is a statement about the installed result, not about
  functions in isolation.
- The scripts are shell and Python glue over the filesystem, `PATH`, and
  environment variables. Their bugs live at those boundaries: a symlink
  replaced instead of followed, a backup overwritten, a `PATH` lookup finding
  the wrong binary, a verify gate that lets a bad config through. Only a real
  run sees them.
- Black box keeps REQ-TEST-018 possible: no test hooks, no `--repo` flag,
  no refactor of the product to be testable. `sync-agents.py:65-69` resolves
  its paths from `__file__`, so a copy of the tree is all the isolation it
  needs.

## Alternatives rejected

| Alternative | Why not |
| --- | --- |
| Unit tests of `strip_comments`, `deep_merge`, `toml_value` | Would need to import the script as a module and still not cover install order, guards, or the shell. Additive, not a substitute. |
| Run tests against the real `$HOME` with backups | One bad test overwrites the live agent config. The backup series exists for the product, not for the test suite. |
| Refactor the scripts for dependency injection (temp-home parameters) | Product change for a test; violates REQ-TEST-018 and adds surface that is itself untested. |

## Consequences

- Each case costs a tree copy and one or more process spawns. The tree is 122
  files; per-case copy is milliseconds.
- Assertions speak the CLI contract (`contracts/cli.md`), so the contract must
  stay accurate or tests become wrong rather than merely weak.
- A bug reachable only by calling an internal function in isolation is not
  covered. Accepted: no such caller exists.
