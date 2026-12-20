# Flows

## F1 — Run the suite

- **Trigger:** the developer runs `python3 -m unittest discover tests`.
- **Happy path:** each case builds a sandbox, runs the real scripts, asserts,
  tears the sandbox down. Exit 0 when every case passes.
- **Failure:** `unittest` prints the failing assertion plus the captured
  command, exit code, stdout and stderr. Exit 1.

## F2 — Rehearse a change before applying it to the real environment

- **Trigger:** any edit to `setup.sh`, the two scripts, an agent file, or a host
  profile.
- **Steps:**
  1. Run the suite; it must be green.
  2. On the real machine, `bash setup.sh render --host <host> --check` — drift
     report, writes nothing.
  3. `bash setup.sh link <tools> --host <host> --dry-run` — preview, writes
     nothing.
  4. Only then run the real `link` / `render`.
- **Failure:** a red case stops the flow before step 2. Step 2 exiting 1 means
  the installed configs differ from the repo: expected after an edit, inspect
  the masked diff. Step 2 exiting 2 means compose/validate/verify failed: do not
  apply.

## F3 — Add a case

1. Pick the next free `T-####` in `testing/cases.md`.
2. Write the case against the harness interface in
   `architecture/modules/harness.md`; no setup code outside the harness.
3. Map the case to its requirement in `testing/trace.md`.
4. Run it; then run the whole suite to prove the new case does not leak state.

## F4 — Triage a failure

- The failure message carries argv, cwd, exit code, stdout, stderr.
- With `KEEP_SANDBOX=1` the sandbox survives and its path is printed; inspect
  `repo/`, `home/`, `bin/`, `*.log`.
- A guard error (`HarnessError`) means the sandbox was not isolated: the case
  does not run at all. Never weaken a guard to make a case pass.

## F5 — Add host-specific prompt text or skills

- **Trigger:** the machine needs its own system-prompt text or personal
  skills, outside this repo.
- **Steps:**
  1. Create `<repo>/../custom_llm/AGENTS.md` (plain markdown) and/or
     `<repo>/../custom_llm/skills/<name>/SKILL.md`, or point `CUSTOM_LLM_DIR`
     at another folder (F5 in `features/custom-llm.md`).
  2. `bash setup.sh link opencode,claude,codex --host <host> --dry-run`.
  3. `bash setup.sh link opencode,claude,codex --host <host>` and restart the
     tools.
- **Failure:** a name collision with a repo skill exits 1 with
  `Custom skill name collision: <name>`; nothing from the overlay is linked
  until the name is changed.
- **Codex note:** Codex has no include file; its prompt text is rendered into
  `~/.codex/config.toml`. Editing `AGENTS.md` later needs
  `setup.sh render --host <host>` (or another `link`).
