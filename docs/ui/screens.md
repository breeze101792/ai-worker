# TUI screens — `setup.sh ui`

Visual and interaction contract for `scripts/setup-ui.sh` (MOD-0004). The
frames below are the reference; the glyph table is the only source of the
characters used.

## Look

- A full-terminal double-line frame on the alternate screen: title bar, body,
  hint bar, bottom border. The body absorbs the slack so the frame always fills
  the window. Body sections are separated by a single rule.
- Colour: cyan accent, green checked box, yellow warning, red error, dim for
  inactive text, blue bar for the cursor row. 16-colour SGR only.
- `NO_COLOR` set (any value) → no SGR at all; the frame and glyphs stay.
- Not a UTF-8 locale → ASCII glyph column from the table below.
- Painting: the whole frame is rendered into an array of exactly `LINES`
  strings of `COLUMNS` cells, then written. A **full** paint (`\e[H\e[J` plus
  every row) happens at entry, on a mode change (rows appear or disappear), when
  the review screen opens or closes, and after a resize. Every other change — a
  cursor move, a toggle, a host or value change — is an **incremental** paint:
  each row that differs is rewritten at `\e[<row>;1H`, so moving the highlight
  touches exactly the two affected rows and nothing is cleared.
- Resize: `SIGWINCH` sets a flag; the loop re-measures with the CPR probe,
  recomputes the layout, and repaints in full only when the size moved. bash
  does not wake a blocked `read` for `SIGWINCH`, so the key read carries a
  one-second timeout and that tick is what lets the flag be seen on an idle
  screen; a keystroke is never delayed. A tick with no keystroke never quits
  (only `q`, `Esc`, or a real EOF does) and sends no probe of its own, so an
  idle screen produces no output. Shrinking below 40 columns or 8 rows takes the same refusal
  path as entry.
- Size comes from a cursor-position report (`\e[999;999H\e[6n`, reply
  `ESC[<rows>;<cols>R`), because `COLUMNS`/`LINES` are not exported by a
  terminal; the environment, then `80x24`, is the fallback. Under 40 columns the
  UI refuses with `ui needs at least 40 columns (have N)`; under 8 rows, with
  `ui needs at least 8 rows (have N)`. Both exit 1 before anything is painted.

## Glyphs

`UI_UTF8` is true when the first non-empty of `LC_ALL`, `LC_CTYPE`, `LANG`
contains `UTF-8` or `utf8` (case-insensitive on the `UTF` part).

| Use | UTF-8 | ASCII |
| --- | --- | --- |
| top-left, top-right | `╔` `╗` | `+` `+` |
| bottom-left, bottom-right | `╚` `╝` | `+` `+` |
| horizontal | `═` | `=` |
| vertical | `║` | `\|` |
| title/body and body/hint rule | `╠══╣` / `╠══╣` | `+==+` |
| section rule | `┄` (U+2504) | `-` |
| cursor marker | `▸` | `>` |
| checked / unchecked | `✓` / `✗` | `x` / `-` |
| arrows in the hint bar | `↑↓←→` | `^v<>` |
| middle dot separator | `·` | `-` |
| value brackets | `‹` `›` | `<` `>` |

SGR: accent `\e[36m`, title `\e[1;36m`, success `\e[32m`, warn `\e[33m`,
error `\e[31m`, dim `\e[2m`, cursor row `\e[44;97m`, reset `\e[0m`. Colour is
applied around glyph and text, never around the padding that fills a row,
except on the cursor row where the whole inner width is painted.

## Geometry

| Value | Rule |
| --- | --- |
| width | `COLUMNS` exactly, borders spanning columns 1..`COLUMNS`; inner width = `COLUMNS - 2`; no centring pad; below 40 columns the UI refuses |
| height | `LINES` exactly: top border, title, rule, `LINES - 6` body rows, rule, hint bar, bottom border. The last row is written without a newline so nothing scrolls. When the content is taller than the body, the body window scrolls around the cursor row. Below 8 rows the UI refuses |
| text | truncated to the inner width, never wrapped; the command on the review screen is the only wrapped element (continuation indent 4) |
| columns | a row is `   <marker> <label padded to 9> <value>`; the label column is fixed so values line up |

## Screen 1 - choices

Captured from the real script at 80x24: 24 rows, 80 columns, no trailing newline
after the bottom border.

```
╔══════════════════════════════════════════════════════════════════════════════╗
║  claude-worker · setup                                                       ║
╠══════════════════════════════════════════════════════════════════════════════╣
║ ▸ Command   ‹ setup ›   ·   setup render pull full check                     ║
║   Host      ‹ none ›                                                         ║
║   Dry run   ‹ no ›                                                           ║
║                                                                              ║
║  Tools                                                             detected  ║
║  ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄║
║   ✓ opencode        detected                                                 ║
║   ✓ claude          detected                                                 ║
║   ✓ codex           detected                                                 ║
║                                                                              ║
║  Groups                                                     core by default  ║
║  ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄║
║   ✓ core                                                                     ║
║   ✗ web                                                                      ║
║   ✗ nas                                                                      ║
║                                                                              ║
║   Run                                                                        ║
║   Quit                                                                       ║
╠══════════════════════════════════════════════════════════════════════════════╣
║  ↑↓/jk move   ←→/hl change   space toggle   enter open   r run   q quit      ║
╚══════════════════════════════════════════════════════════════════════════════╝
```

`enter` on `Run`, or `r` from any row on Screen 1, opens Screen 2 for the
current selection.

## Defaults

| Field | Default |
| --- | --- |
| mode | `setup` |
| host | the `--host` seed, else `HOST_PROFILE`, else the remembered host, else `none` |
| tools | the remembered tools, else the **detected** tools; if neither gives a set, every tool checked |
| groups | the `--group` seed, else `SKILL_GROUP`, else the remembered groups, else `core` alone when the group table has a `core` row, else the first group row |
| dry run | `--dry-run` seed, else off |

Detection, per tool (no external command): present when `command -v <tool>`
succeeds (a bash builtin), or when its config directory exists —
`~/.config/opencode`, `~/.claude`, `~/.codex`. The `detected` column always
shows that probe; a remembered tool set replaces the probe as the default
boxes. The probe never changes anything on disk.

The **remembered selection** is the last applied pick, read from
`<repo>/.ui-state` (MOD-0004). It seeds the boxes only; the screen shows no new
field for it. A remembered field that does not validate against the host or
group table is ignored for that field, and the default above applies.

## Screen 2 - review

```
╔══════════════════════════════════════════════════════════════════════════════╗
║  claude-worker · review                                                      ║
╠══════════════════════════════════════════════════════════════════════════════╣
║   $ bash /repo/setup.sh link                                                 ║
║    opencode,claude,codex --host nixlab --group core                          ║
║                                                                              ║
║  ! skills outside the selected groups will be unlinked                       ║
║                                                                              ║
║                                                                              ║
║                                                                              ║
╠══════════════════════════════════════════════════════════════════════════════╣
║  enter run   esc back   q quit                                               ║
╚══════════════════════════════════════════════════════════════════════════════╝
```

Warning lines are `warn`-coloured, prefix `!`. The command line is `accent`
after the `$` prompt. The command wraps at the inner width with a 4-space
continuation indent; it is never truncated.

| Condition | Warning |
| --- | --- |
| host is `none` | `! no provider or model will be installed (--host none)` |
| groups are a strict subset | `! skills outside the selected groups will be unlinked` |
| dry run is on | `! nothing will be written (--dry-run)` |
| mode is `check` | `drift exits 1; that is the report, not a failure` (dim) |

## Screen 3 - run

The frame is left before the child starts: the UI prints a short rule, the
command, then the child's output directly on the terminal. Nothing is captured.

```
── run ────────────────────────────────────────────────────────────────
  $ bash /repo/setup.sh link opencode,claude --host nixlab --group core

  [child output]

✓ linked. Restart the tools.
  press any key to return
```

The result line starts with `✓` (`success`) on exit 0, `!` (`error`) on 1 or 2,
and `!` (`warn`) on any other status. Text is the table in MOD-0004.

After a key the UI re-enters the alternate screen on Screen 1 with the
selection retained and the cursor on `Run`.

A run that exits 0, whose mode is `setup`, `render`, `pull`, or `full`, and
that is not a dry run, also writes the remembered selection to
`<repo>/.ui-state` before the screen returns. Nothing about the result screen
changes: no extra line, no prompt. `check`, a dry run, a failed run, and a quit
write nothing.
