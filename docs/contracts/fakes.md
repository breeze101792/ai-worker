# IF-0004 — fake external binaries

The protocol the scripts under test expect from the two external programs, and
which the fakes in `tests/fakes/` implement (MOD-0002).

## IF-0004a — `ollama`

| Aspect | Contract | Source |
| --- | --- | --- |
| invocation | `ollama pull <model>`, one call per model in the host profile's `pull` list, in list order | `setup.sh:363-372` |
| success | exit 0 | `setup.sh:370` (the line runs under `set -e`) |
| failure | non-zero exit aborts the script | `setup.sh:2` |
| lookup | resolved through `PATH`; absence is checked with `command -v ollama` first | `setup.sh:347-350` |

Fake: records each argv to `$FAKE_OLLAMA_LOG`, exits `$FAKE_OLLAMA_FAIL` or 0.

## IF-0004b — `opencode` (verification call)

| Aspect | Contract | Source |
| --- | --- | --- |
| invocation | `opencode debug config --standalone --print-logs` | `render-configs.py:166` |
| lookup | `shutil.which("opencode")`; `None` → verification skipped with a stderr warning | `:848-853` |
| environment | `OPENCODE_CONFIG_DIR=<scratch>`, `XDG_CONFIG_HOME/DATA_HOME/CACHE_HOME/STATE_HOME` under the scratch dir, cwd = scratch dir | `:801-817` |
| timeout | 30 s; on expiry the process group is killed and install fails | `:178`, `:811-846` |
| accepts | exit 0 and the config path (or its `realpath`) appears in stdout, and no `configuration normalization diagnostic` line on stderr naming the path with `kind=invalid` | `:778-798` |
| rejects | non-zero exit; or exit 0 without the config path in stdout; or a `kind=invalid` diagnostic naming the path | `:778-798` |

Fake: modes `ok`, `fail`, `noread`, `invalid`, `unsupported` as in MOD-0002.
`unsupported` is the non-rejecting diagnostic class (`render-configs.py:180-183`).
