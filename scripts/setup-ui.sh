#!/usr/bin/env bash
set -euo pipefail

# Interactive front end for setup.sh: choose the host, tools, groups, and mode,
# review the exact command, run it, and report what its exit code means
# (MOD-0004, docs/ui/screens.md). Runs on the bash 3.2 that macOS ships: no
# associative array, no mapfile, no case modification, no fractional `read -t`.
# It calls no external command: the frame is printf of ANSI escapes, the keys
# are `read -s -n 1`, and tool detection is the `command -v` builtin.

# --- declarations ---

UI_SELF="${BASH_SOURCE[0]}"
case "$UI_SELF" in
  */*) UI_SELF_DIR="${UI_SELF%/*}" ;;
  *)   UI_SELF_DIR="." ;;
esac
ROOT="$(cd "$UI_SELF_DIR/.." && pwd)"
SETUP_SH="$ROOT/setup.sh"
UI_STATE="$ROOT/.ui-state"

HOST_NONE="none"
HOST_SUFFIX=".jsonc"
GROUP_ALL="all"
GROUP_CORE="core"
# Tool names are restated here because bash cannot enumerate setup.sh's `case`;
# the set must match the Available list in `setup.sh help`.
UI_TOOLS=(opencode claude codex)

# The mode table order is the cycle order on Screen 1.
MODE_SETUP="setup"
MODE_RENDER="render"
MODE_PULL="pull"
MODE_FULL="full"
MODE_CHECK="check"
UI_MODES=("$MODE_SETUP" "$MODE_RENDER" "$MODE_PULL" "$MODE_FULL" "$MODE_CHECK")

DEFAULT_COLS=80
DEFAULT_LINES=24
MIN_WIDTH=40
MIN_ROWS=8

# Left in the key variable when `read -t` timed out: bash 3.2 returns 1 on a
# timeout and leaves the variable untouched, so the status alone cannot tell a
# timeout from an EOF, which empties it.
KEY_TIMEOUT_MARK=$'\x01'

CUR_SHOW=$'\e[?25h'
CUR_HIDE=$'\e[?25l'
SCR_ENTER=$'\e[?1049h'
SCR_LEAVE=$'\e[?1049l'
SCR_CLEAR=$'\e[H\e[J'
SGR_OFF=$'\e[0m'

# 16-colour SGR codes. ui_sgr turns one into an escape, or into nothing when
# NO_COLOR says the terminal is not to be painted.
SGR_ACCENT="36"
SGR_TITLE="1;36"
SGR_OK="32"
SGR_WARN="33"
SGR_ERR="31"
SGR_DIM="2"
SGR_CURSOR="44;97"

# Frame glyphs: the UTF-8 column of the screens.md glyph table, or its ASCII
# column. Both are assigned once at entry by ui_glyphs.
G_TL=""; G_TR=""; G_BL=""; G_BR=""; G_H=""; G_V=""
G_RULE_L=""; G_RULE_R=""; G_SECTION=""; G_MARK=""
G_CHECK=""; G_CROSS=""; G_UP=""; G_DOWN=""; G_LEFT=""; G_RIGHT=""
G_DOT=""; G_LT=""; G_GT=""; G_RUN=""

# bash refreshes COLUMNS/LINES only after a foreground command, so the single
# read at entry usually finds neither set and ui_size takes the defaults below.
shopt -s checkwinsize
# Seeds, then what the picker edits.
SEED_HOST=""
SEED_HOST_SET=false
SEED_GROUP=""
SEED_GROUP_SET=false
UI_PRINT_PLAN=false
UI_DRY=0

# The remembered selection read from UI_STATE; empty means absent or invalid.
STATE_HOST=""
STATE_TOOLS=""
STATE_GROUPS=""

UI_MODE="$MODE_SETUP"
UI_HOST=0
UI_HOSTS=()
UI_GROUPS=()
UI_TOOL_ON=()
UI_TOOL_DETECTED=()
UI_GROUP_ON=()
# Set by the probe: >0 when it pre-checked the tools, and 1 when the group
# selection is the default rather than a seed. Both drive a frame note.
UI_PROBE=0
UI_GROUP_DEFAULT=0

# Screen state.
UI_SCREEN="choice"
UI_ROW=0
UI_ROW_KIND=()
UI_ROW_KEY=()
UI_FOCUS=""
UI_KEY=""
UI_NOTICE=""
UI_PLAN=()
UI_SPEC=""
UI_LINE=""
UI_CMD=""
UI_RESULT=""
UI_RESULT_TONE=""
UI_RUNNING=0
UI_TRAPS=0
UI_LEFT=0

# Geometry, set by ui_size from the terminal's own report.
UI_COLS=""
UI_LINES=""
UI_WIDTH="$DEFAULT_COLS"
UI_INNER=$((DEFAULT_COLS - 2))
UI_HBAR=""
UI_UTF8=0
UI_COLOR=0
# Bytes swallowed while waiting for the size report; they are keys, not a reply.
UI_PENDING=""

# One line under construction: the text with its SGR, and its visible width.
UI_LB=""
UI_POS=0
UI_SGR=""
UI_BAR=""
# Set for the cursor row: the whole row is painted, so inner SGR is suppressed.
UI_PLAIN=0

# The frame: inner strings already padded to UI_INNER, and the cursor row.
UI_SCR=()
UI_SCR_CURSOR=-1
UI_HINT=""
UI_NOTES=()
# The rendered frame: exactly UI_LINES strings of UI_COLUMNS cells each, the
# copy on screen, and what the next draw needs to do with it.
UI_TITLE=""
UI_BLANK=""
UI_CUR=()
UI_PREV=()
UI_DIRTY="full"
UI_TITLE_ROW=""
UI_CELL=""
UI_RESIZE=0
UI_BEFORE=""


# --- helpers ---

fail() { printf '%s\n' "$*" >&2; }

# Sets UI_SGR to the escape for one code, or to "" when colour is off.
ui_sgr() {
  if [[ "$UI_COLOR" == 1 && -n "$1" ]]; then
    UI_SGR=$'\e['"$1"'m'
  else
    UI_SGR=""
  fi
}

# Repeats a glyph: UI_BAR.
ui_bar() {
  local i=0
  UI_BAR=""
  while [[ $i -lt $2 ]]; do
    UI_BAR="$UI_BAR$1"
    i=$((i + 1))
  done
}

# Starts a line, appends text with an optional colour code, and pads it to the
# frame's inner width. Text longer than the line is truncated, never wrapped.
ui_lb() { UI_LB=""; UI_POS=0; }

ui_add() {
  local text="$1" code="${2:-}" room
  room=$((UI_INNER - UI_POS))
  if [[ $room -le 0 ]]; then
    return 0
  fi
  if [[ ${#text} -gt $room ]]; then
    text="${text:0:$room}"
  fi
  if [[ -n "$code" && "$UI_PLAIN" != 1 ]]; then
    ui_sgr "$code"
    if [[ -n "$UI_SGR" ]]; then
      UI_LB="$UI_LB$UI_SGR$text$SGR_OFF"
    else
      UI_LB="$UI_LB$text"
    fi
  else
    UI_LB="$UI_LB$text"
  fi
  UI_POS=$((UI_POS + ${#text}))
}

ui_fill() {
  while [[ $UI_POS -lt $UI_INNER ]]; do
    UI_LB="$UI_LB "
    UI_POS=$((UI_POS + 1))
  done
}

# Pads with spaces up to a column, never past the inner width.
ui_pad_to() {
  local target="$1"
  if [[ $target -gt $UI_INNER ]]; then
    target="$UI_INNER"
  fi
  while [[ $UI_POS -lt $target ]]; do
    ui_add " " ""
  done
}

# Ends the line: UI_LINE. The cursor row is painted across the whole width, so
# its inner colours were already suppressed.
ui_finish() {
  ui_fill
  if [[ "$1" == 1 && "$UI_COLOR" == 1 ]]; then
    ui_sgr "$SGR_CURSOR"
    UI_LINE="$UI_SGR$UI_LB$SGR_OFF"
  else
    UI_LINE="$UI_LB"
  fi
  UI_PLAIN=0
}

# Idempotent: the INT/TERM handlers and the EXIT trap all run it, and only the
# first call writes the restore escapes.
ui_leave() {
  if [[ "$UI_LEFT" == 1 ]]; then
    return 0
  fi
  UI_LEFT=1
  printf '%s%s' "$CUR_SHOW" "$SCR_LEAVE"
}

# The child owns the terminal on the run screen, so an interrupt there belongs
# to the child; its own status is reported instead.
ui_interrupt() {
  if [[ "$UI_RUNNING" == 1 ]]; then
    return 0
  fi
  ui_leave
  exit 130
}

# A terminate during the run is the child's too: suppressing it here keeps the
# UI waiting for the status it is going to report.
ui_terminate() {
  if [[ "$UI_RUNNING" == 1 ]]; then
    return 0
  fi
  ui_leave
  exit 143
}

ui_enter() {
  if [[ "$UI_TRAPS" == 0 ]]; then
    trap ui_interrupt INT
    trap ui_terminate TERM
    trap ui_leave EXIT
    # A resize only raises a flag: painting inside the trap would interleave
    # with the read. A trapped signal does not wake a blocked `read` here, so
    # the read also ticks once a second; that tick is what makes an idle screen
    # follow a resize, and it costs no keystroke latency.
    trap ui_on_winch WINCH 2>/dev/null || true
    UI_TRAPS=1
  fi
  UI_LEFT=0
  printf '%s%s' "$SCR_ENTER" "$CUR_HIDE"
}

# Trap body only: the key loop notices the flag and repaints.
ui_on_winch() { UI_RESIZE=1; }

# UTF-8 in the first non-empty locale variable selects the Unicode glyphs, but
# only when bash itself is in multibyte mode: a UTF-8 name whose locale is not
# generated still leaves bash counting bytes, and the frame would go ragged.
ui_locale() {
  local value="" probe=$'\xc3\xa9'
  UI_UTF8=0
  if [[ -n "${LC_ALL:-}" ]]; then
    value="$LC_ALL"
  elif [[ -n "${LC_CTYPE:-}" ]]; then
    value="$LC_CTYPE"
  elif [[ -n "${LANG:-}" ]]; then
    value="$LANG"
  fi
  if [[ ${#probe} -ne 1 ]]; then
    return 0
  fi
  case "$value" in
    *[Uu][Tt][Ff]-8*|*[Uu][Tt][Ff]8*) UI_UTF8=1 ;;
  esac
}

ui_glyphs() {
  if [[ "$UI_UTF8" == 1 ]]; then
    G_TL="╔"; G_TR="╗"; G_BL="╚"; G_BR="╝"; G_H="═"; G_V="║"
    G_RULE_L="╠"; G_RULE_R="╣"; G_SECTION="┄"; G_MARK="▸"
    G_CHECK="✓"; G_CROSS="✗"
    G_UP="↑"; G_DOWN="↓"; G_LEFT="←"; G_RIGHT="→"
    G_DOT="·"; G_LT="‹"; G_GT="›"; G_RUN="─"
  else
    G_TL="+"; G_TR="+"; G_BL="+"; G_BR="+"; G_H="="; G_V="|"
    G_RULE_L="+"; G_RULE_R="+"; G_SECTION="-"; G_MARK=">"
    G_CHECK="x"; G_CROSS="-"
    G_UP="^"; G_DOWN="v"; G_LEFT="<"; G_RIGHT=">"
    G_DOT="-"; G_LT="<"; G_GT=">"; G_RUN="-"
  fi
}

ui_colour() {
  UI_COLOR=1
  if [[ -n "${NO_COLOR+set}" ]]; then
    UI_COLOR=0
  fi
}

# The terminal does not export COLUMNS/LINES and a non-interactive bash never
# asks it, so ask for a cursor-position report: the terminal answers
# ESC[<rows>;<cols>R on stdin. Anything that is not a valid reply was typed by
# the user and is replayed as the first key.
ui_query_size() {
  local a="" b="" rows="" cols=""
  printf '\e[999;999H\e[6n'
  if IFS=';' read -r -s -t 1 -d R a b; then
    a="${a#$'\e'}"
    a="${a#'['}"
    case "$a" in
      ''|*[!0-9]*) a="" ;;
    esac
    case "$b" in
      ''|*[!0-9]*) b="" ;;
    esac
    rows="$a"
    cols="$b"
  fi
  # Whatever the probe moved the cursor over is cleared by the first paint.
  printf '\e[H'
  if [[ -n "$rows" && -n "$cols" ]]; then
    UI_COLS="$cols"
    UI_LINES="$rows"
    return 0
  fi
  if [[ -n "$a" ]]; then
    UI_PENDING="$a"
  fi
  return 0
}

# Geometry is read once, at entry: a resize after this point is not followed.
ui_size() {
  local cols="" lines=""
  ui_query_size
  cols="$UI_COLS"
  lines="$UI_LINES"
  if [[ -z "$cols" ]]; then
    cols="${COLUMNS:-}"
  fi
  if [[ -z "$lines" ]]; then
    lines="${LINES:-}"
  fi
  case "$cols" in
    ''|*[!0-9]*) cols="$DEFAULT_COLS" ;;
  esac
  case "$lines" in
    ''|*[!0-9]*) lines="$DEFAULT_LINES" ;;
  esac
  UI_COLS="$cols"
  UI_LINES="$lines"
  # Below the minimum there is no usable column layout: refuse rather than wrap
  # every row. Nothing has been painted yet, so leaving the screen is all it
  # takes.
  if [[ $cols -lt $MIN_WIDTH ]]; then
    ui_leave
    fail "ui needs at least $MIN_WIDTH columns (have $cols)"
    exit 1
  fi
  if [[ $lines -lt $MIN_ROWS ]]; then
    ui_leave
    fail "ui needs at least $MIN_ROWS rows (have $lines)"
    exit 1
  fi
  UI_WIDTH="$cols"
  UI_INNER=$((UI_WIDTH - 2))
  ui_locale
  ui_glyphs
  ui_colour
  ui_bar "$G_H" "$UI_INNER"
  UI_HBAR="$UI_BAR"
}

# The printed plan is split on whitespace, so neither the repository path nor
# anything derived from it may contain a space or a shell metacharacter.
ui_path_ok() {
  case "$1" in
    ''|*[!A-Za-z0-9._/-]*) return 1 ;;
  esac
  return 0
}

ui_tty_ok() {
  if [[ "${TERM:-}" == "dumb" ]]; then
    return 1
  fi
  if [[ ! -t 0 || ! -t 1 ]]; then
    return 1
  fi
  return 0
}

# --- discovery ---

# The glob runs in a subshell with C collation for byte order; the UI itself
# keeps the user's locale so `${#}` counts characters for the frame.
ui_discover_hosts() {
  local out="" name
  out="$(
    LC_ALL=C
    for path in "$ROOT"/hosts/*"$HOST_SUFFIX"; do
      if [[ ! -f "$path" ]]; then
        continue
      fi
      name="${path##*/}"
      printf '%s\n' "${name%"$HOST_SUFFIX"}"
    done
  )"
  UI_HOSTS=("$HOST_NONE")
  while IFS= read -r name; do
    if [[ -z "$name" ]]; then
      continue
    fi
    UI_HOSTS+=("$name")
  done <<< "$out"
}

# One row of `list-groups` is "name  count  members"; `all` is the union, not a
# group, so it is not a checkbox. A row that does not start with a group name is
# a broken table, not a group.
ui_group_name_ok() {
  case "$1" in
    ''|*[!A-Za-z0-9._-]*) return 1 ;;
  esac
  return 0
}

ui_discover_groups() {
  local out="" line name count=0
  if ! out="$(bash "$SETUP_SH" list-groups)"; then
    fail "list-groups failed; cannot build the group table"
    exit 2
  fi
  UI_GROUPS=()
  while IFS= read -r line; do
    name="${line%% *}"
    if [[ "$name" == "$GROUP_ALL" ]]; then
      continue
    fi
    if ! ui_group_name_ok "$name"; then
      fail "Unexpected list-groups row: $line"
      exit 2
    fi
    UI_GROUPS+=("$name")
    count=$((count + 1))
  done <<< "$out"
  if [[ $count -eq 0 ]]; then
    fail "list-groups printed no groups"
    exit 2
  fi
}

# --- remembered selection ---

ui_state_host_ok() {
  local spec="$1" idx
  if [[ "$spec" == "$HOST_NONE" ]]; then
    return 0
  fi
  if [[ -z "$spec" ]]; then
    return 1
  fi
  for idx in "${!UI_HOSTS[@]}"; do
    if [[ "${UI_HOSTS[$idx]}" == "$spec" ]]; then
      return 0
    fi
  done
  return 1
}

ui_state_tools_ok() {
  local spec="$1" rest="" part="" idx found
  if [[ -z "$spec" ]]; then
    return 1
  fi
  case "$spec" in
    *,|,*|*,,*) return 1 ;;
  esac
  rest="$spec"
  while [[ -n "$rest" ]]; do
    case "$rest" in
      *,*) part="${rest%%,*}"; rest="${rest#*,}" ;;
      *)   part="$rest"; rest="" ;;
    esac
    found=0
    for idx in "${!UI_TOOLS[@]}"; do
      if [[ "${UI_TOOLS[$idx]}" == "$part" ]]; then
        found=1
      fi
    done
    if [[ $found -eq 0 ]]; then
      return 1
    fi
  done
  return 0
}

ui_state_groups_ok() {
  local spec="$1" rest="" part="" idx found
  if [[ "$spec" == "$GROUP_ALL" ]]; then
    return 0
  fi
  if [[ -z "$spec" ]]; then
    return 1
  fi
  case "$spec" in
    *,|,*|*,,*) return 1 ;;
  esac
  rest="$spec"
  while [[ -n "$rest" ]]; do
    case "$rest" in
      *,*) part="${rest%%,*}"; rest="${rest#*,}" ;;
      *)   part="$rest"; rest="" ;;
    esac
    found=0
    for idx in "${!UI_GROUPS[@]}"; do
      if [[ "${UI_GROUPS[$idx]}" == "$part" ]]; then
        found=1
      fi
    done
    if [[ $found -eq 0 ]]; then
      return 1
    fi
  done
  return 0
}

# Reads UI_STATE into STATE_HOST, STATE_TOOLS, and STATE_GROUPS. Every failure
# path leaves a field empty, so the picker falls back to its own default; the
# file is parsed, never sourced.
ui_state_read() {
  local line="" key="" value=""
  STATE_HOST=""
  STATE_TOOLS=""
  STATE_GROUPS=""
  if [[ -L "$UI_STATE" || ! -f "$UI_STATE" || ! -r "$UI_STATE" ]]; then
    return 0
  fi
  {
    while IFS= read -r line; do
      case "$line" in
        *=*) ;;
        *) continue ;;
      esac
      key="${line%%=*}"
      value="${line#*=}"
      case "$key" in
        host)
          if ui_state_host_ok "$value"; then
            STATE_HOST="$value"
          fi
          ;;
        tools)
          if ui_state_tools_ok "$value"; then
            STATE_TOOLS="$value"
          fi
          ;;
        groups)
          if ui_state_groups_ok "$value"; then
            STATE_GROUPS="$value"
          fi
          ;;
      esac
    done
  } 2>/dev/null < "$UI_STATE" || true
  return 0
}

# Records the selection of a run that exited 0. Re-reads the file so a field
# this mode did not use keeps its value; an invalid or unknown line is dropped.
ui_state_write() {
  local host="" tools="" groups=""
  if [[ "$UI_DRY" == 1 || "$UI_MODE" == "$MODE_CHECK" ]]; then
    return 0
  fi
  if [[ -L "$UI_STATE" || -d "$UI_STATE" ]]; then
    return 0
  fi
  if [[ -e "$UI_STATE" && ! -f "$UI_STATE" ]]; then
    return 0
  fi
  ui_state_read
  host="$STATE_HOST"
  tools="$STATE_TOOLS"
  groups="$STATE_GROUPS"
  case "$UI_MODE" in
    "$MODE_SETUP"|"$MODE_FULL")
      host="${UI_HOSTS[$UI_HOST]}"
      ui_tools_spec
      tools="$UI_SPEC"
      ui_groups_spec
      if [[ -z "$UI_SPEC" ]]; then
        groups="$GROUP_ALL"
      else
        groups="$UI_SPEC"
      fi
      ;;
    "$MODE_RENDER"|"$MODE_PULL")
      host="${UI_HOSTS[$UI_HOST]}"
      ;;
    *)
      return 0
      ;;
  esac
  {
    if [[ -n "$host" ]]; then
      printf 'host=%s\n' "$host"
    fi
    if [[ -n "$tools" ]]; then
      printf 'tools=%s\n' "$tools"
    fi
    if [[ -n "$groups" ]]; then
      printf 'groups=%s\n' "$groups"
    fi
  } 2>/dev/null > "$UI_STATE" || true
  return 0
}

# --- seeding ---

# A tool is present when it is on PATH (the `command -v` builtin, no fork) or
# when its config directory exists under $HOME. Nothing is written.
ui_tool_present() {
  local tool="$1" home="${HOME:-}"
  if command -v "$tool" >/dev/null 2>&1; then
    return 0
  fi
  case "$tool" in
    opencode) [[ -n "$home" && -d "$home/.config/opencode" ]] ;;
    claude)   [[ -n "$home" && -d "$home/.claude" ]] ;;
    codex)    [[ -n "$home" && -d "$home/.codex" ]] ;;
    *)        return 1 ;;
  esac
}

ui_seed_tools() {
  local idx=0 rest="" part="" found=0 detected=0
  UI_TOOL_ON=()
  UI_TOOL_DETECTED=()
  for idx in "${!UI_TOOLS[@]}"; do
    if ui_tool_present "${UI_TOOLS[$idx]}"; then
      UI_TOOL_DETECTED+=(1)
      detected=$((detected + 1))
    else
      UI_TOOL_DETECTED+=(0)
    fi
  done
  UI_PROBE=$detected
  if [[ -n "$STATE_TOOLS" ]]; then
    for idx in "${!UI_TOOLS[@]}"; do
      UI_TOOL_ON+=(0)
    done
    rest="$STATE_TOOLS"
    while [[ -n "$rest" ]]; do
      case "$rest" in
        *,*) part="${rest%%,*}"; rest="${rest#*,}" ;;
        *)   part="$rest"; rest="" ;;
      esac
      for idx in "${!UI_TOOLS[@]}"; do
        if [[ "${UI_TOOLS[$idx]}" == "$part" ]]; then
          UI_TOOL_ON[$idx]=1
        fi
      done
    done
    return 0
  fi
  for idx in "${!UI_TOOLS[@]}"; do
    if [[ $detected -gt 0 ]]; then
      UI_TOOL_ON+=("${UI_TOOL_DETECTED[$idx]}")
    else
      UI_TOOL_ON+=(1)
    fi
  done
}

ui_seed_host() {
  local spec="" idx
  if $SEED_HOST_SET; then
    if [[ -z "$SEED_HOST" ]]; then
      fail "Empty --host value"
      return 1
    fi
    spec="$SEED_HOST"
  elif [[ -n "${HOST_PROFILE+set}" ]]; then
    if [[ -z "$HOST_PROFILE" ]]; then
      fail "Empty --host value"
      return 1
    fi
    spec="$HOST_PROFILE"
  elif [[ -n "$STATE_HOST" ]]; then
    spec="$STATE_HOST"
  fi
  if [[ -z "$spec" ]]; then
    UI_HOST=0
    return 0
  fi
  for idx in "${!UI_HOSTS[@]}"; do
    if [[ "${UI_HOSTS[$idx]}" == "$spec" ]]; then
      UI_HOST="$idx"
      return 0
    fi
  done
  fail "Unknown host: $spec"
  return 1
}

ui_seed_groups() {
  local spec="" rest="" part="" idx found pick=0
  UI_GROUP_DEFAULT=0
  UI_GROUP_ON=()
  for idx in "${!UI_GROUPS[@]}"; do
    UI_GROUP_ON+=(1)
  done
  if $SEED_GROUP_SET; then
    if [[ -z "$SEED_GROUP" ]]; then
      fail "Empty --group value"
      return 1
    fi
    spec="$SEED_GROUP"
  elif [[ -n "${SKILL_GROUP+set}" ]]; then
    if [[ -z "$SKILL_GROUP" ]]; then
      fail "Empty --group value"
      return 1
    fi
    spec="$SKILL_GROUP"
  elif [[ -n "$STATE_GROUPS" ]]; then
    spec="$STATE_GROUPS"
  fi
  if [[ -z "$spec" ]]; then
    # The default is `core` alone, or the first row when the table has no core.
    for idx in "${!UI_GROUPS[@]}"; do
      if [[ "${UI_GROUPS[$idx]}" == "$GROUP_CORE" ]]; then
        pick="$idx"
      fi
    done
    for idx in "${!UI_GROUP_ON[@]}"; do
      UI_GROUP_ON[$idx]=0
    done
    UI_GROUP_ON[$pick]=1
    UI_GROUP_DEFAULT=1
    return 0
  fi
  if [[ "$spec" == "$GROUP_ALL" ]]; then
    return 0
  fi
  case "$spec" in
    *,|,*|*,,*)
      fail "Unknown skill group: (empty)"
      return 1
      ;;
  esac
  for idx in "${!UI_GROUP_ON[@]}"; do
    UI_GROUP_ON[$idx]=0
  done
  rest="$spec"
  while [[ -n "$rest" ]]; do
    case "$rest" in
      *,*) part="${rest%%,*}"; rest="${rest#*,}" ;;
      *)   part="$rest"; rest="" ;;
    esac
    found=0
    for idx in "${!UI_GROUPS[@]}"; do
      if [[ "${UI_GROUPS[$idx]}" == "$part" ]]; then
        UI_GROUP_ON[$idx]=1
        found=1
      fi
    done
    if [[ $found -eq 0 ]]; then
      fail "Unknown skill group: $part"
      return 1
    fi
  done
  return 0
}

# --- the plan ---

ui_mode_available() {
  case "$1" in
    "$MODE_PULL"|"$MODE_FULL")
      [[ "${UI_HOSTS[$UI_HOST]}" != "$HOST_NONE" ]]
      ;;
    *)
      return 0
      ;;
  esac
}

ui_mode_has_dry() { [[ "$1" != "$MODE_CHECK" ]]; }

ui_mode_has_tools() { [[ "$1" == "$MODE_SETUP" || "$1" == "$MODE_FULL" ]]; }

ui_tools_spec() {
  local idx out="" sep=""
  for idx in "${!UI_TOOLS[@]}"; do
    if [[ "${UI_TOOL_ON[$idx]}" != 1 ]]; then
      continue
    fi
    out="$out$sep${UI_TOOLS[$idx]}"
    sep=","
  done
  UI_SPEC="$out"
}

# An empty spec means every group: `all` and the omission are the same thing.
ui_groups_spec() {
  local idx checked=0 out="" sep=""
  for idx in "${!UI_GROUPS[@]}"; do
    if [[ "${UI_GROUP_ON[$idx]}" != 1 ]]; then
      continue
    fi
    checked=$((checked + 1))
    out="$out$sep${UI_GROUPS[$idx]}"
    sep=","
  done
  if [[ $checked -eq ${#UI_GROUPS[@]} ]]; then
    UI_SPEC=""
  else
    UI_SPEC="$out"
  fi
}

# A word may carry `,` as the list separator: every comma-separated part, and
# every word without one, must be plain, so the printed line splits on
# whitespace into the argv it names.
ui_part_ok() {
  case "$1" in
    ''|*[!A-Za-z0-9._-]*) return 1 ;;
  esac
  return 0
}

ui_plan_word_ok() {
  local rest="$1" part=""
  if [[ "$1" != *,* ]]; then
    ui_part_ok "$1"
    return $?
  fi
  rest="$1"
  while [[ -n "$rest" ]]; do
    case "$rest" in
      *,*) part="${rest%%,*}"; rest="${rest#*,}" ;;
      *)   part="$rest"; rest="" ;;
    esac
    if ! ui_part_ok "$part"; then
      return 1
    fi
  done
  return 0
}

# The single place an argv shape is written; both the run screen and
# --print-plan call it. --host is always emitted, because an omitted host would
# let HOST_PROFILE decide and could trip the renderer's downgrade guard.
build_plan() {
  local mode="$1" word
  UI_PLAN=()
  case "$mode" in
    "$MODE_SETUP")
      ui_tools_spec
      UI_PLAN=(link "$UI_SPEC")
      ;;
    "$MODE_FULL")
      ui_tools_spec
      UI_PLAN=(all "$UI_SPEC")
      ;;
    "$MODE_RENDER") UI_PLAN=(render) ;;
    "$MODE_PULL")   UI_PLAN=(pull) ;;
    "$MODE_CHECK")  UI_PLAN=(render --check) ;;
  esac
  UI_PLAN+=(--host "${UI_HOSTS[$UI_HOST]}")
  case "$mode" in
    "$MODE_SETUP"|"$MODE_FULL")
      ui_groups_spec
      if [[ -n "$UI_SPEC" ]]; then
        UI_PLAN+=(--group "$UI_SPEC")
      fi
      ;;
  esac
  if [[ "$mode" != "$MODE_CHECK" && "$UI_DRY" == 1 ]]; then
    UI_PLAN+=(--dry-run)
  fi
  for word in "${UI_PLAN[@]}"; do
    if ! ui_plan_word_ok "$word"; then
      fail "Invalid plan word: $word"
      return 2
    fi
  done
  return 0
}

ui_plan_line() {
  local word
  UI_CMD="bash $SETUP_SH"
  for word in "${UI_PLAN[@]}"; do
    UI_CMD="$UI_CMD $word"
  done
}

ui_plan_has() {
  local word
  for word in "${UI_PLAN[@]}"; do
    if [[ "$word" == "$1" ]]; then
      return 0
    fi
  done
  return 1
}

ui_print_plan() {
  local mode word
  # The printed plan is split on whitespace by its consumer, so this is the only
  # path that needs a path without spaces; the interactive run execs an array.
  if ! ui_path_ok "$ROOT" || ! ui_path_ok "$SETUP_SH"; then
    fail "Repository path is not supported: $ROOT (whitespace and special characters break the printed plan)"
    return 2
  fi
  for mode in "${UI_MODES[@]}"; do
    if ! ui_mode_available "$mode"; then
      continue
    fi
    build_plan "$mode" || return 2
    printf 'bash %s' "$SETUP_SH"
    for word in "${UI_PLAN[@]}"; do
      printf ' %s' "$word"
    done
    printf '\n'
  done
  return 0
}

# --- frame pieces ---

ui_blank() {
  ui_lb
  ui_finish 0
}

# A section header: indented title in accent, note dim and right-aligned. A note
# that cannot be right-aligned keeps one separating space; with no room at all
# it is dropped.
ui_header_row() {
  local target
  ui_lb
  ui_add "  " ""
  ui_add "$1" "$SGR_ACCENT"
  if [[ -n "$2" ]]; then
    target=$((UI_INNER - 2 - ${#2}))
    if [[ $target -gt $UI_POS ]]; then
      ui_pad_to "$target"
    elif [[ $UI_POS -lt $UI_INNER ]]; then
      ui_add " " ""
    fi
    ui_add "$2" "$SGR_DIM"
  fi
  ui_finish 0
}

# The rule under a section header: fills from the indent to the frame edge.
ui_section_row() {
  ui_lb
  ui_add "  " ""
  ui_bar "$G_SECTION" $((UI_INNER - 2))
  ui_add "$UI_BAR" "$SGR_DIM"
  ui_finish 0
}

ui_marker() {
  if [[ "$1" == 1 ]]; then
    ui_add " $G_MARK " ""
  else
    ui_add "   " ""
  fi
}

# A setting row's label column: nine characters and a separating space.
ui_label() {
  local out="$1"
  while [[ ${#out} -lt 9 ]]; do
    out="$out "
  done
  ui_add "$out " ""
}

ui_setting_row() {
  local cur="$1" label="$2" value="$3"
  ui_lb
  ui_marker "$cur"
  ui_label "$label"
  ui_add "$G_LT" "$SGR_DIM"
  ui_add " " ""
  ui_add "$value" ""
  ui_add " " ""
  ui_add "$G_GT" "$SGR_DIM"
  ui_finish "$cur"
}

ui_tool_row() {
  local idx="$1" cur="$2" mark="" code=""
  if [[ "${UI_TOOL_ON[$idx]}" == 1 ]]; then
    mark="$G_CHECK"
    code="$SGR_OK"
  else
    mark="$G_CROSS"
    code="$SGR_DIM"
  fi
  ui_lb
  ui_marker "$cur"
  ui_add "$mark" "$code"
  ui_add " " ""
  ui_add "${UI_TOOLS[$idx]}" ""
  if [[ "${UI_TOOL_DETECTED[$idx]}" == 1 ]]; then
    if [[ $UI_POS -lt 21 ]]; then
      ui_pad_to 21
    elif [[ $UI_POS -lt $UI_INNER ]]; then
      ui_add " " ""
    fi
    ui_add "detected" "$SGR_DIM"
  fi
  ui_finish "$cur"
}

ui_group_row() {
  local idx="$1" cur="$2" mark="" code=""
  if [[ "${UI_GROUP_ON[$idx]}" == 1 ]]; then
    mark="$G_CHECK"
    code="$SGR_OK"
  else
    mark="$G_CROSS"
    code="$SGR_DIM"
  fi
  ui_lb
  ui_marker "$cur"
  ui_add "$mark" "$code"
  ui_add " " ""
  ui_add "${UI_GROUPS[$idx]}" ""
  ui_finish "$cur"
}

ui_action_row() {
  local cur="$1" label="$2"
  ui_lb
  ui_marker "$cur"
  ui_add "$label" ""
  ui_finish "$cur"
}

# --- the choice screen ---

ui_rows() {
  local idx
  UI_ROW_KIND=(mode host)
  UI_ROW_KEY=("" "")
  if ui_mode_has_dry "$UI_MODE"; then
    UI_ROW_KIND+=(dry)
    UI_ROW_KEY+=("")
  fi
  if ui_mode_has_tools "$UI_MODE"; then
    for idx in "${!UI_TOOLS[@]}"; do
      UI_ROW_KIND+=(tool)
      UI_ROW_KEY+=("$idx")
    done
    for idx in "${!UI_GROUPS[@]}"; do
      UI_ROW_KIND+=(group)
      UI_ROW_KEY+=("$idx")
    done
  fi
  UI_ROW_KIND+=(run quit)
  UI_ROW_KEY+=("" "")
}

ui_cursor_clamp() {
  local idx count=${#UI_ROW_KIND[@]}
  if [[ -n "$UI_FOCUS" ]]; then
    for idx in "${!UI_ROW_KIND[@]}"; do
      if [[ "${UI_ROW_KIND[$idx]}" == "$UI_FOCUS" ]]; then
        UI_ROW="$idx"
      fi
    done
    UI_FOCUS=""
  fi
  if [[ $UI_ROW -ge $count ]]; then
    UI_ROW=$((count - 1))
  fi
  if [[ $UI_ROW -lt 0 ]]; then
    UI_ROW=0
  fi
}

ui_row_line() {
  local idx="$1" cur=0 kind="${UI_ROW_KIND[$1]}" key="${UI_ROW_KEY[$1]}"
  if [[ "$idx" -eq "$UI_ROW" ]]; then
    cur=1
  fi
  UI_PLAIN="$cur"
  case "$kind" in
    mode)
      ui_lb
      ui_marker "$cur"
      ui_label "Command"
      ui_add "$G_LT" "$SGR_DIM"
      ui_add " " ""
      ui_add "$UI_MODE" ""
      ui_add " " ""
      ui_add "$G_GT" "$SGR_DIM"
      ui_add "   " ""
      ui_add "$G_DOT" "$SGR_DIM"
      ui_add "   " ""
      ui_add "${UI_MODES[*]}" "$SGR_DIM"
      ui_finish "$cur"
      ;;
    host)
      ui_setting_row "$cur" "Host" "${UI_HOSTS[$UI_HOST]}"
      ;;
    dry)
      if [[ "$UI_DRY" == 1 ]]; then
        ui_setting_row "$cur" "Dry run" "yes"
      else
        ui_setting_row "$cur" "Dry run" "no"
      fi
      ;;
    tool)
      ui_tool_row "$key" "$cur"
      ;;
    group)
      ui_group_row "$key" "$cur"
      ;;
    run)
      ui_action_row "$cur" "Run"
      ;;
    quit)
      ui_action_row "$cur" "Quit"
      ;;
  esac
}

ui_build_choice() {
  local idx=0 prev="" note=""
  ui_rows
  ui_cursor_clamp
  UI_SCR=()
  UI_SCR_CURSOR=-1
  while [[ $idx -lt ${#UI_ROW_KIND[@]} ]]; do
    case "${UI_ROW_KIND[$idx]}" in
      tool)
        if [[ "$prev" != "tool" ]]; then
          ui_blank
          UI_SCR+=("$UI_LINE")
          note=""
          if [[ $UI_PROBE -gt 0 ]]; then
            note="detected"
          fi
          ui_header_row "Tools" "$note"
          UI_SCR+=("$UI_LINE")
          ui_section_row
          UI_SCR+=("$UI_LINE")
        fi
        ;;
      group)
        if [[ "$prev" != "group" ]]; then
          ui_blank
          UI_SCR+=("$UI_LINE")
          note=""
          if [[ "$UI_GROUP_DEFAULT" == 1 ]]; then
            note="$GROUP_CORE by default"
          fi
          ui_header_row "Groups" "$note"
          UI_SCR+=("$UI_LINE")
          ui_section_row
          UI_SCR+=("$UI_LINE")
        fi
        ;;
      run)
        ui_blank
        UI_SCR+=("$UI_LINE")
        ;;
    esac
    prev="${UI_ROW_KIND[$idx]}"
    ui_row_line "$idx"
    if [[ $idx -eq $UI_ROW ]]; then
      UI_SCR_CURSOR=${#UI_SCR[@]}
    fi
    UI_SCR+=("$UI_LINE")
    idx=$((idx + 1))
  done
  ui_hint_choice
}

ui_hint_choice() {
  ui_lb
  if [[ -n "$UI_NOTICE" ]]; then
    ui_add "  " ""
    ui_add "$UI_NOTICE" "$SGR_WARN"
    UI_NOTICE=""
    ui_finish 0
    UI_HINT="$UI_LINE"
    return 0
  fi
  ui_add "  " ""
  ui_add "$G_UP$G_DOWN/jk" "$SGR_ACCENT"
  ui_add " move   " "$SGR_DIM"
  ui_add "$G_LEFT$G_RIGHT/hl" "$SGR_ACCENT"
  ui_add " change   " "$SGR_DIM"
  ui_add "space" "$SGR_ACCENT"
  ui_add " toggle   " "$SGR_DIM"
  ui_add "enter" "$SGR_ACCENT"
  ui_add " open   " "$SGR_DIM"
  ui_add "r" "$SGR_ACCENT"
  ui_add " run   " "$SGR_DIM"
  ui_add "q" "$SGR_ACCENT"
  ui_add " quit" "$SGR_DIM"
  ui_finish 0
  UI_HINT="$UI_LINE"
}

# --- the review screen ---

# The command is the only wrapped element: words are packed to the inner width,
# the first line after the `$ ` prompt, the rest indented four spaces.
ui_cmd_line() {
  ui_lb
  if [[ "$2" == 1 ]]; then
    ui_add '   $ ' "$SGR_DIM"
  else
    ui_add "    " ""
  fi
  ui_add "$1" "$SGR_ACCENT"
  ui_finish 0
  UI_SCR+=("$UI_LINE")
}

ui_cmd_rows() {
  local rest="$UI_CMD" word="" line="" room=$((UI_INNER - 5)) first=1
  local -a words=()
  while [[ -n "$rest" ]]; do
    case "$rest" in
      *" "*) word="${rest%% *}"; rest="${rest#* }" ;;
      *)     word="$rest"; rest="" ;;
    esac
    words+=("$word")
  done
  line=""
  for word in ${words[@]+"${words[@]}"}; do
    if [[ -z "$line" ]]; then
      line="$word"
    elif [[ $((${#line} + 1 + ${#word})) -le $room ]]; then
      line="$line $word"
    else
      ui_cmd_line "$line" "$first"
      first=0
      line="$word"
      room=$((UI_INNER - 4))
    fi
  done
  if [[ -n "$line" ]]; then
    ui_cmd_line "$line" "$first"
  fi
}

# A review note: a warning with a `!`, or the dim non-warning line.
ui_note() {
  ui_lb
  ui_add "  " ""
  if [[ "$2" == 1 ]]; then
    ui_add "$1" "$SGR_DIM"
  else
    ui_add "! " "$SGR_WARN"
    ui_add "$1" "$SGR_WARN"
  fi
  ui_finish 0
  UI_NOTES+=("$UI_LINE")
}

ui_build_review() {
  build_plan "$UI_MODE" || exit 2
  ui_plan_line
  UI_NOTES=()
  if [[ "${UI_HOSTS[$UI_HOST]}" == "$HOST_NONE" ]]; then
    ui_note "no provider or model will be installed (--host none)" 0
  fi
  if ui_plan_has --group; then
    ui_note "skills outside the selected groups will be unlinked" 0
  fi
  if ui_plan_has --dry-run; then
    ui_note "nothing will be written (--dry-run)" 0
  fi
  if [[ "$UI_MODE" == "$MODE_CHECK" ]]; then
    ui_note "drift exits 1; that is the report, not a failure" 1
  fi
  UI_SCR=()
  UI_SCR_CURSOR=-1
  ui_cmd_rows
  if [[ -n "${UI_NOTES[0]:-}" ]]; then
    ui_blank
    UI_SCR+=("$UI_LINE")
    UI_SCR+=("${UI_NOTES[@]}")
  fi
  ui_hint_review
}

# Builds the frame for the current screen: UI_SCR, UI_HINT and UI_TITLE.
ui_build_frame() {
  if [[ "$UI_SCREEN" == "review" ]]; then
    ui_build_review
    UI_TITLE="claude-worker $G_DOT review"
  else
    ui_build_choice
    UI_TITLE="claude-worker $G_DOT setup"
  fi
}

ui_hint_review() {
  ui_lb
  ui_add "  " ""
  ui_add "enter" "$SGR_ACCENT"
  ui_add " run   " "$SGR_DIM"
  ui_add "esc" "$SGR_ACCENT"
  ui_add " back   " "$SGR_DIM"
  ui_add "q" "$SGR_ACCENT"
  ui_add " quit" "$SGR_DIM"
  ui_finish 0
  UI_HINT="$UI_LINE"
}

# --- painting ---

ui_border_line() { UI_CELL="$1$UI_HBAR$2"; }

# Builds the whole frame into UI_CUR: exactly UI_LINES strings of UI_COLUMNS
# cells each, SGR included, and writes nothing.
ui_render() {
  local base=${#UI_SCR[@]} body=$((UI_LINES - 6))
  local start=0 idx=0 stop=0 inner=""
  if [[ $body -lt 1 ]]; then
    body=1
  fi
  if [[ $base -gt $body ]]; then
    start=$((base - body))
    if [[ $UI_SCR_CURSOR -ge 0 ]]; then
      start=$((UI_SCR_CURSOR - body / 2))
      if [[ $start -gt $((base - body)) ]]; then
        start=$((base - body))
      fi
      if [[ $start -lt 0 ]]; then
        start=0
      fi
    fi
  fi
  ui_lb
  ui_add "  " ""
  ui_add "$UI_TITLE" "$SGR_TITLE"
  ui_finish 0
  UI_TITLE_ROW="$UI_LINE"
  ui_blank
  UI_BLANK="$UI_LINE"
  UI_CUR=()
  ui_border_line "$G_TL" "$G_TR"
  UI_CUR+=("$UI_CELL")
  UI_CUR+=("$G_V$UI_TITLE_ROW$G_V")
  ui_border_line "$G_RULE_L" "$G_RULE_R"
  UI_CUR+=("$UI_CELL")
  stop=$((start + body))
  idx=$start
  while [[ $idx -lt $stop ]]; do
    if [[ $idx -lt $base ]]; then
      inner="${UI_SCR[$idx]}"
    else
      inner="$UI_BLANK"
    fi
    UI_CUR+=("$G_V$inner$G_V")
    idx=$((idx + 1))
  done
  ui_border_line "$G_RULE_L" "$G_RULE_R"
  UI_CUR+=("$UI_CELL")
  UI_CUR+=("$G_V$UI_HINT$G_V")
  ui_border_line "$G_BL" "$G_BR"
  UI_CUR+=("$UI_CELL")
}

# Full paint: clear, then every row. The last row carries no newline, which
# would scroll a screen that is exactly LINES tall.
ui_paint_all() {
  local idx=0 last=$(( ${#UI_CUR[@]} - 1 ))
  printf '%s' "$SCR_CLEAR"
  while [[ $idx -lt $last ]]; do
    printf '%s\n' "${UI_CUR[$idx]}"
    idx=$((idx + 1))
  done
  printf '%s' "${UI_CUR[$last]}"
  UI_PREV=("${UI_CUR[@]}")
}

# Incremental paint: only the rows that differ, each positioned absolutely. A
# frame of a different height cannot be patched, so it is repainted whole.
ui_flush() {
  local idx=0 row=1
  if [[ ${#UI_CUR[@]} -ne ${#UI_PREV[@]} ]]; then
    ui_paint_all
    return 0
  fi
  while [[ $idx -lt ${#UI_CUR[@]} ]]; do
    if [[ "${UI_CUR[$idx]}" != "${UI_PREV[$idx]}" ]]; then
      printf '\e[%d;1H%s' "$row" "${UI_CUR[$idx]}"
    fi
    idx=$((idx + 1))
    row=$((row + 1))
  done
  UI_PREV=("${UI_CUR[@]}")
}

# --- keys and edits ---

ui_read_key() {
  local ch="" next="" third="" rc=0
  UI_KEY=""
  if [[ -n "$UI_PENDING" ]]; then
    ch="${UI_PENDING:0:1}"
    UI_PENDING="${UI_PENDING:1}"
  elif ch="$KEY_TIMEOUT_MARK" && IFS= read -s -n 1 -r -t 1 ch; then
    : # one key
  else
    rc=$?
    if [[ "$ch" == "$KEY_TIMEOUT_MARK" || $rc -gt 128 ]]; then
      # Nothing typed within the tick. The tick only ends the blocked read so a
      # WINCH flag left by the trap is seen; an idle screen is not re-measured,
      # because a size query's reply could be echoed onto the frame.
      return 0
    fi
    if [[ "$UI_RESIZE" == 1 ]]; then
      return 0
    fi
    UI_KEY="EOF"
    return 0
  fi
  case "$ch" in
    ''|$'\n')
      UI_KEY="ENTER"
      ;;
    ' ')
      UI_KEY="SPACE"
      ;;
    k) UI_KEY="UP" ;;
    j) UI_KEY="DOWN" ;;
    h) UI_KEY="LEFT" ;;
    l) UI_KEY="RIGHT" ;;
    r) UI_KEY="RUN" ;;
    q) UI_KEY="QUIT" ;;
    $'\e')
      # bash 3.2 rejects a fractional `read -t`, so a bare Esc waits up to one
      # second before the UI acts on it.
      UI_KEY="ESC"
      if IFS= read -s -n 1 -r -t 1 next; then
        if [[ "$next" == "[" ]]; then
          if IFS= read -s -n 1 -r -t 1 third; then
            case "$third" in
              A) UI_KEY="UP" ;;
              B) UI_KEY="DOWN" ;;
              C) UI_KEY="RIGHT" ;;
              D) UI_KEY="LEFT" ;;
            esac
          fi
        fi
      fi
      ;;
    *)
      UI_KEY="OTHER"
      ;;
  esac
}

ui_move() {
  local count=${#UI_ROW_KIND[@]}
  UI_ROW=$(((UI_ROW + $1 + count) % count))
}

ui_mode_step() {
  local idx=0 n count=${#UI_MODES[@]}
  for n in "${!UI_MODES[@]}"; do
    if [[ "${UI_MODES[$n]}" == "$UI_MODE" ]]; then
      idx="$n"
    fi
  done
  while :; do
    idx=$(((idx + $1 + count) % count))
    if ui_mode_available "${UI_MODES[$idx]}"; then
      UI_MODE="${UI_MODES[$idx]}"
      return 0
    fi
  done
}

ui_host_step() {
  local count=${#UI_HOSTS[@]}
  UI_HOST=$(((UI_HOST + $1 + count) % count))
  if ! ui_mode_available "$UI_MODE"; then
    UI_MODE="$MODE_SETUP"
  fi
}

ui_dry_toggle() {
  if [[ "$UI_DRY" == 1 ]]; then
    UI_DRY=0
  else
    UI_DRY=1
  fi
}

ui_toggle_tool() {
  local idx="$1" n on=0
  if [[ "${UI_TOOL_ON[$idx]}" != 1 ]]; then
    UI_TOOL_ON[$idx]=1
    return 0
  fi
  for n in "${!UI_TOOL_ON[@]}"; do
    if [[ "${UI_TOOL_ON[$n]}" == 1 ]]; then
      on=$((on + 1))
    fi
  done
  if [[ $on -le 1 ]]; then
    UI_NOTICE="last tool cannot be cleared"
    return 0
  fi
  UI_TOOL_ON[$idx]=0
}

ui_toggle_group() {
  local idx="$1" n on=0
  if [[ "${UI_GROUP_ON[$idx]}" != 1 ]]; then
    UI_GROUP_ON[$idx]=1
    return 0
  fi
  for n in "${!UI_GROUP_ON[@]}"; do
    if [[ "${UI_GROUP_ON[$n]}" == 1 ]]; then
      on=$((on + 1))
    fi
  done
  if [[ $on -le 1 ]]; then
    UI_NOTICE="last group cannot be cleared"
    return 0
  fi
  UI_GROUP_ON[$idx]=0
}

ui_change() {
  local kind="${UI_ROW_KIND[$UI_ROW]}" key="${UI_ROW_KEY[$UI_ROW]}"
  UI_DIRTY="flush"
  case "$kind" in
    mode)
      ui_mode_step "$1"
      # A different mode reads a different set of rows: repaint, do not patch.
      UI_DIRTY="full"
      ;;
    host)  ui_host_step "$1" ;;
    dry)   ui_dry_toggle ;;
    tool)  ui_toggle_tool "$key" ;;
    group) ui_toggle_group "$key" ;;
  esac
}

# --- the run ---

ui_result() {
  UI_RESULT=""
  UI_RESULT_TONE="warn"
  case "$1" in
    0)
      UI_RESULT_TONE="ok"
      case "$UI_MODE" in
        "$MODE_SETUP")  UI_RESULT="linked. Restart the tools." ;;
        "$MODE_RENDER") UI_RESULT="configs installed. Restart the tools." ;;
        "$MODE_PULL")   UI_RESULT="models pulled." ;;
        "$MODE_FULL")   UI_RESULT="pulled and linked. Restart the tools." ;;
        "$MODE_CHECK")  UI_RESULT="no drift." ;;
      esac
      ;;
    1)
      UI_RESULT_TONE="err"
      case "$UI_MODE" in
        "$MODE_CHECK") UI_RESULT="drift found: installed configs differ from the repo" ;;
        "$MODE_PULL")  UI_RESULT="pull failed - see output above" ;;
        "$MODE_FULL")  UI_RESULT="failed - see output above; nothing was linked" ;;
        *)             UI_RESULT="failed - see output above" ;;
      esac
      ;;
    2)
      UI_RESULT_TONE="err"
      UI_RESULT="config error - see output above"
      ;;
    *)
      UI_RESULT="stopped (exit $1) - re-run to finish; link and render are idempotent"
      ;;
  esac
}

ui_run_rule() {
  local line="$G_RUN$G_RUN run " i=0 count
  count=$((UI_WIDTH - ${#line}))
  while [[ $i -lt $count ]]; do
    line="$line$G_RUN"
    i=$((i + 1))
  done
  ui_sgr "$SGR_DIM"
  printf '%s%s%s\n' "$UI_SGR" "$line" "$SGR_OFF"
}

ui_run() {
  local rc=0 glyph="!" tone=""
  ui_leave
  ui_run_rule
  ui_sgr "$SGR_ACCENT"
  printf '  $ %s%s\n\n' "$UI_CMD" "$SGR_OFF"
  UI_RUNNING=1
  if bash "$SETUP_SH" "${UI_PLAN[@]}"; then
    rc=0
  else
    rc=$?
  fi
  UI_RUNNING=0
  if [[ $rc -eq 0 ]]; then
    ui_state_write
  fi
  ui_result "$rc"
  if [[ "$UI_RESULT_TONE" == "ok" ]]; then
    glyph="$G_CHECK"
    tone="$SGR_OK"
  elif [[ "$UI_RESULT_TONE" == "err" ]]; then
    tone="$SGR_ERR"
  else
    tone="$SGR_WARN"
  fi
  ui_sgr "$tone"
  printf '\n%s %s%s\n' "$glyph" "$UI_RESULT" "$SGR_OFF"
  printf '\n  press any key to return\n'
  ui_read_key
  UI_SCREEN="choice"
  UI_FOCUS="run"
  ui_enter
  UI_DIRTY="full"
}

# --- handlers ---

ui_handle_choice() {
  local kind="${UI_ROW_KIND[$UI_ROW]}"
  UI_DIRTY="flush"
  case "$UI_KEY" in
    QUIT|EOF) exit 0 ;;
    UP)       ui_move -1 ;;
    DOWN)     ui_move 1 ;;
    LEFT)     ui_change -1 ;;
    RIGHT)    ui_change 1 ;;
    SPACE)    ui_change 1 ;;
    RUN)
      UI_SCREEN="review"
      UI_DIRTY="full"
      ;;
    ENTER)
      case "$kind" in
        run)
          UI_SCREEN="review"
          UI_DIRTY="full"
          ;;
        quit) exit 0 ;;
      esac
      ;;
    ESC) exit 0 ;;
  esac
}

ui_handle_review() {
  UI_DIRTY="flush"
  case "$UI_KEY" in
    ENTER)    ui_run ;;
    ESC)
      UI_SCREEN="choice"
      UI_DIRTY="full"
      ;;
    QUIT|EOF) exit 0 ;;
  esac
}

# Repaints, reads one key, and answers a resize before acting on that key: the
# frame on screen must match the terminal before a key read against it is used.
ui_main() {
  ui_enter
  ui_size
  UI_DIRTY="full"
  while :; do
    ui_build_frame
    ui_render
    case "$UI_DIRTY" in
      full) ui_paint_all ;;
      flush) ui_flush ;;
    esac
    UI_DIRTY="flush"
    ui_read_key
    if [[ "$UI_RESIZE" == 1 ]]; then
      UI_RESIZE=0
      UI_BEFORE="$UI_COLS:$UI_LINES"
      ui_size
      if [[ "$UI_COLS:$UI_LINES" != "$UI_BEFORE" ]]; then
        ui_build_frame
        ui_render
        ui_paint_all
      fi
    fi
    if [[ -n "$UI_KEY" ]]; then
      case "$UI_SCREEN" in
        review) ui_handle_review ;;
        *)      ui_handle_choice ;;
      esac
    fi
  done
}

# --- entry ---

while [[ $# -gt 0 ]]; do
  case "$1" in
    --host)
      if [[ $# -lt 2 ]]; then
        fail "--host needs a value"
        exit 1
      fi
      SEED_HOST="$2"
      SEED_HOST_SET=true
      shift
      ;;
    --host=*)
      SEED_HOST="${1#--host=}"
      SEED_HOST_SET=true
      ;;
    --group)
      if [[ $# -lt 2 ]]; then
        fail "--group needs a value"
        exit 1
      fi
      SEED_GROUP="$2"
      SEED_GROUP_SET=true
      shift
      ;;
    --group=*)
      SEED_GROUP="${1#--group=}"
      SEED_GROUP_SET=true
      ;;
    --dry-run)
      UI_DRY=1
      ;;
    --print-plan)
      UI_PRINT_PLAN=true
      ;;
    *)
      fail "Unknown argument: $1"
      exit 1
      ;;
  esac
  shift
done

# The picker needs a real terminal; the plan dump is the scriptable path.
if ! $UI_PRINT_PLAN; then
  if ! ui_tty_ok; then
    fail "ui needs a terminal (or use --print-plan)"
    exit 1
  fi
fi

ui_discover_hosts
ui_discover_groups
ui_state_read
ui_seed_tools
ui_seed_host || exit 1
ui_seed_groups || exit 1

if $UI_PRINT_PLAN; then
  ui_print_plan || exit 2
  exit 0
fi

ui_main
