#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# Output styling. The level tags are colored only when writing to a terminal,
# so redirected output and log files stay plain. Each stream is checked on its
# own. Disable color with NO_COLOR (https://no-color.org) or TERM=dumb.
SGR_INFO='1;34'   # bold blue
SGR_WARN='1;33'   # bold yellow
SGR_ERROR='1;31'  # bold red
SGR_OK='1;32'     # bold green

color_tag() {
  # Args: <fd> <sgr-code> <tag>. Returns the tag wrapped in color when that fd
  # is a terminal and color is enabled, otherwise the plain tag.
  local fd="$1" sgr="$2" tag="$3"
  if [[ -t "$fd" && -z "${NO_COLOR:-}" && "${TERM:-}" != "dumb" ]]; then
    printf '\033[%sm%s\033[0m' "$sgr" "$tag"
  else
    printf '%s' "$tag"
  fi
}

TAG_INFO="$(color_tag 1 "$SGR_INFO" '[INFO]')"
TAG_WARN="$(color_tag 2 "$SGR_WARN" '[WARN]')"
TAG_ERROR="$(color_tag 2 "$SGR_ERROR" '[ERROR]')"
TAG_OK="$(color_tag 1 "$SGR_OK" '[OK]')"
TAG_MISSING="$(color_tag 2 "$SGR_ERROR" '[MISSING]')"

# Tool registry: name -> one "source|destination|type" line per target.
# Add new tools here.
#   type=file:    symlink a single file
#   type=dir:     symlink a directory (created in-repo if missing)
#   type=entries: make the destination a real directory and symlink each entry
#                 of the source directory into it, one link per entry
#   type=render:NAME: render that tool's config and install it. The entry has
#                 no source and no destination: the renderer owns the general
#                 source, the host profile, and the target path.
#
# A tool config is rendered, never linked: it is composed from its general
# source and the selected host profile, so one repo serves every machine.
RENDER_HELPER="$SCRIPT_DIR/scripts/render-configs.py"
RENDER_ENTRY_PREFIX="render:"
# Render order for the render command; matches scripts/render-configs.py.
RENDER_TOOLS=(opencode claude codex)
HOSTS_DIR="$SCRIPT_DIR/hosts"
HOST_PROFILE_SUFFIX=".jsonc"
HOST_NONE="none"
# True when the user explicitly asked for `--host none`, so the renderer can
# tell a deliberate downgrade from a forgotten --host.
HOST_DOWNGRADE=false

TOOL_CLAUDE_CLAUDE_MD_SRC="$SCRIPT_DIR/claude/CLAUDE.md"
TOOL_CLAUDE_CLAUDE_MD_DST="$HOME/.claude/CLAUDE.md"
TOOL_CLAUDE_AGENTS_DIR_SRC="$SCRIPT_DIR/claude/agents"
TOOL_CLAUDE_AGENTS_DIR_DST="$HOME/.claude/agents"
TOOL_CLAUDE_COMMANDS_DIR_SRC="$SCRIPT_DIR/claude/commands"
TOOL_CLAUDE_COMMANDS_DIR_DST="$HOME/.claude/commands"
TOOL_CLAUDE_SKILLS_DIR_SRC="$SCRIPT_DIR/claude/skills"
TOOL_CLAUDE_SKILLS_DIR_DST="$HOME/.claude/skills"
TOOL_OPENCODE_AGENTSMD_SRC="$SCRIPT_DIR/opencode/AGENTS.md"
TOOL_OPENCODE_AGENTSMD_DST="$HOME/.config/opencode/AGENTS.md"
TOOL_OPENCODE_AGENTS_SRC="$SCRIPT_DIR/opencode/agents"
TOOL_OPENCODE_AGENTS_DST="$HOME/.config/opencode/agents"
TOOL_OPENCODE_SKILLS_SRC="$SCRIPT_DIR/opencode/skills"
TOOL_OPENCODE_SKILLS_DST="$HOME/.config/opencode/skills"
TOOL_OPENCODE_COMMANDS_SRC="$SCRIPT_DIR/opencode/commands"
TOOL_OPENCODE_COMMANDS_DST="$HOME/.config/opencode/commands"
TOOL_OPENCODE_PLUGINS_SRC="$SCRIPT_DIR/opencode/plugins"
TOOL_OPENCODE_PLUGINS_DST="$HOME/.config/opencode/plugins"
TOOL_CODEX_AGENTS_DIR_SRC="$SCRIPT_DIR/codex/agents"
TOOL_CODEX_AGENTS_DIR_DST="$HOME/.codex/agents"
TOOL_CODEX_SKILLS_DIR_SRC="$SCRIPT_DIR/codex/skills"
TOOL_CODEX_SKILLS_DIR_DST="$HOME/.agents/skills"
TOOL_CODEX_AGENTSMD_SRC="$SCRIPT_DIR/codex/AGENTS.md"
TOOL_CODEX_AGENTSMD_DST="$HOME/.codex/AGENTS.md"

# Skill groups: name -> space-separated members. A member is a skill or command
# basename; a command member omits its .md suffix. A command and the skill it
# loads share a group, so --group drops them together.
#   core  shared skills and every command except /webapp
#   web   webapp-design and its /webapp command
# `all` is the union of every group and is also the default.
declare -A SKILL_GROUPS=(
  [core]="staffing private-search project-design review-feature design docs hire implement review testarch"
  [web]="webapp-design webapp"
)
SKILL_GROUPS_ALL="${SKILL_GROUPS[core]} ${SKILL_GROUPS[web]}"

# Active skill selection. SELECT_ALL keeps the default behaviour: link every
# entry. Otherwise SELECTED holds the member names to link.
SELECT_ALL=true
declare -A SELECTED=()

# Where a group member may live. A command member exists as <name>.md here.
SKILL_MEMBER_DIRS=(
  "$SCRIPT_DIR/opencode/skills"
  "$SCRIPT_DIR/opencode/commands"
  "$SCRIPT_DIR/claude/skills"
  "$SCRIPT_DIR/claude/commands"
  "$SCRIPT_DIR/codex/skills"
)

usage() {
  cat <<EOF
claude-worker setup — initialize ollama models and tool settings

Usage: $(basename "$0") [options] <command>

Commands:
  pull              Pull the selected host's ollama models
  render            Render the opencode, claude, and codex configs from their
                    general sources and the selected host profile, then install
                    them. Without a host the config carries no provider and no
                    model, so each tool uses its own default.
                    An install first loads the composed opencode config with the
                    real opencode binary, when it is on PATH; a rejected config
                    installs nothing. A foreign file is renamed to
                    <target>.bak first, then the target is replaced.
                    Add --dry-run to see the diff, or --check to report drift
                    and exit 1 instead of installing.
  link [TOOLS]      Symlink tool settings to the right paths and render each
                    tool's config.
                    TOOLS is a comma-separated list to link
                    (default: opencode). Available: claude, opencode, codex
                    Example: link claude
                    Skills and commands are linked per entry: each gets its
                    own symlink in a real directory, so you can keep a local
                    skill beside the shared ones.
                    Select skill groups with --group or SKILL_GROUP.
  list-groups       List skill groups with their member counts and members
  sync [ARGS]       Check or propagate opencode agent changes into the Claude
                    Code and Codex mirrors. Defaults to a drift report.
                    ARGS pass straight to scripts/sync-agents.py:
                      sync                          report drift (exit 1 if any)
                      sync apply <agent>            copy body + description
                      sync apply <agent> --dry-run  show the diff only
                      sync apply --all              every agent (review first)
                      sync list                     per-agent mirror state
                    --tool claude|codex|both must come after the action word,
                    e.g. \`sync apply <agent> --tool codex\`.
  all [TOOLS]       Run pull + link (default if no command given)
  help              Show this help message

Options:
  -h, --help        Show this help message
  --dry-run         Show the changes without writing anything. render and pull
                    report what they would do; no target is installed and the
                    verifier does not run.
  --check           Print a masked diff per drifted target, write nothing, and
                    exit 1 when any target differs. Valid only with render.
  --host <name>     Host profile to render and pull from, at hosts/<name>.jsonc.
                    --host=<name> is also accepted. Without it, or with
                    --host none, the configs are rendered with no provider and
                    no model, so each tool uses its own default.
                    The host is --host when given, else HOST_PROFILE, else
                    none; the machine's hostname is never consulted.
                    Ignored by list-groups, sync, and help.
  --group <names>   Link only the named skill groups, comma-separated.
                    --group=<names> is also accepted. Available groups:
                      core  shared skills and every command but /webapp
                      web   webapp-design and its /webapp command
                      all   every group (the default)
                    \`all\` cannot be combined with another group.
                    Ignored by pull, sync, and help.

Environment:
  HOST_PROFILE      Host profile to use when --host is absent (default: none)
                    Same names as --host, e.g. HOST_PROFILE=nixlab
  SKILL_GROUP       Skill groups to link when --group is absent (default: all)
                    Comma-separated, e.g. SKILL_GROUP=core,web

Exit codes:
  0  Success
  1  Drift under --check, or a usage error
  2  Compose, validate, verify, or IO error

Examples:
  $(basename "$0") render --host nixlab
  $(basename "$0") render --host nixlab --check
  $(basename "$0") render --host nixlab --dry-run
  $(basename "$0") render
  HOST_PROFILE=nixlab $(basename "$0") render
  $(basename "$0") pull --host nixlab
  $(basename "$0") link
  $(basename "$0") link --host nixlab
  $(basename "$0") link --group core
  $(basename "$0") link --group=web
  SKILL_GROUP=core,web $(basename "$0") link
  $(basename "$0") list-groups
  $(basename "$0") link claude
  $(basename "$0") link claude,opencode
  $(basename "$0") all claude,opencode
  $(basename "$0") all claude --dry-run
EOF
}

info()  { echo "$TAG_INFO  $*"; }
warn()  { echo "$TAG_WARN  $*" >&2; }
err()   { echo "$TAG_ERROR $*" >&2; }

# Resolve a tool name to "src|dst|type" lines (one per target).
# A render entry leaves the source and destination empty: the renderer owns
# both. Returns 1 if unknown.
resolve_tool() {
  local name="$1"
  case "$name" in
    claude)
      echo "||${RENDER_ENTRY_PREFIX}claude"
      echo "$TOOL_CLAUDE_CLAUDE_MD_SRC|$TOOL_CLAUDE_CLAUDE_MD_DST|file"
      echo "$TOOL_CLAUDE_AGENTS_DIR_SRC|$TOOL_CLAUDE_AGENTS_DIR_DST|dir"
      echo "$TOOL_CLAUDE_COMMANDS_DIR_SRC|$TOOL_CLAUDE_COMMANDS_DIR_DST|entries"
      echo "$TOOL_CLAUDE_SKILLS_DIR_SRC|$TOOL_CLAUDE_SKILLS_DIR_DST|entries"
      ;;
    opencode)
      echo "||${RENDER_ENTRY_PREFIX}opencode"
      echo "$TOOL_OPENCODE_AGENTSMD_SRC|$TOOL_OPENCODE_AGENTSMD_DST|file"
      echo "$TOOL_OPENCODE_AGENTS_SRC|$TOOL_OPENCODE_AGENTS_DST|dir"
      echo "$TOOL_OPENCODE_SKILLS_SRC|$TOOL_OPENCODE_SKILLS_DST|entries"
      echo "$TOOL_OPENCODE_COMMANDS_SRC|$TOOL_OPENCODE_COMMANDS_DST|entries"
      echo "$TOOL_OPENCODE_PLUGINS_SRC|$TOOL_OPENCODE_PLUGINS_DST|entries"
      ;;
    codex)
      echo "||${RENDER_ENTRY_PREFIX}codex"
      echo "$TOOL_CODEX_AGENTS_DIR_SRC|$TOOL_CODEX_AGENTS_DIR_DST|dir"
      echo "$TOOL_CODEX_SKILLS_DIR_SRC|$TOOL_CODEX_SKILLS_DIR_DST|entries"
      echo "$TOOL_CODEX_AGENTSMD_SRC|$TOOL_CODEX_AGENTSMD_DST|file"
      ;;
    *) err "Unknown tool: $name (available: claude, opencode, codex)"; return 1 ;;
  esac
}

# LSP tools that must be installed manually on the host.
# (opencode auto-installs: clangd, bash-language-server, lua-ls.
#  Project-scoped npm deps: typescript, pyright — not checked here.)
# Format: "binary|opencode_server_label|install_hint"
LSP_DEPS=(
  "go|gopls|Install Go: brew install go  (or apt: golang-go)"
  "rust-analyzer|rust|Install rust-analyzer: brew install rust-analyzer  (or: rustup component add rust-analyzer)"
)

# Print a report of missing LSP toolchains for opencode.
check_lsp_deps() {
  local missing=0
  info "Checking LSP toolchains for opencode..."
  for entry in "${LSP_DEPS[@]}"; do
    IFS='|' read -r bin label hint <<< "$entry"
    if command -v "$bin" >/dev/null 2>&1; then
      info "  $TAG_OK      $bin (opencode server: $label)"
    else
      warn "  $TAG_MISSING $bin (opencode server: $label)"
      warn "            -> $hint"
      missing=$((missing+1))
    fi
  done
  if [[ $missing -gt 0 ]]; then
    echo "" >&2
    warn "$missing LSP toolchain(s) missing. opencode will not start those servers until installed."
    warn "Auto-installing servers (clangd, bash, lua-ls) is enabled by default."
    warn "Disable with: export OPENCODE_DISABLE_LSP_DOWNLOAD=true"
  else
    info "All host-required LSP toolchains present."
  fi
}

# Fail early when the config renderer cannot run. It needs tomllib (3.11+).
require_renderer() {
  if [[ ! -f "$RENDER_HELPER" ]]; then
    err "Render helper not found: $RENDER_HELPER"
    return 1
  fi
  if ! command -v python3 >/dev/null 2>&1; then
    err "python3 is required to render configs (needs the tomllib module, Python 3.11+)"
    return 1
  fi
}

# Print the target the renderer installs for one tool. The renderer owns the
# path, so ask it rather than repeating it here.
render_target() {
  local tool="$1"
  python3 "$RENDER_HELPER" --print-target "$tool"
}

# Render one tool's config and install it. Args: <tool_name> [--dry-run|--check]
# The renderer composes and validates the config. An install then loads the
# opencode target with the real binary, renames a foreign file to <target>.bak,
# and replaces the target atomically; --dry-run and --check write nothing, and
# --check exits 1 on drift.
render_one() {
  local tool="$1"
  local mode="${2:-}"
  local target
  local -a render_args=() host_args=()

  mapfile -t host_args < <(host_render_args)
  render_args+=("${host_args[@]+"${host_args[@]}"}")
  case "$mode" in
    --dry-run|--check) render_args+=("$mode") ;;
    "")                render_args+=(--verify --backup-if-foreign) ;;
    *)
      err "Unknown render mode: $mode"
      return 2
      ;;
  esac
  render_args+=("$tool")

  if [[ "$mode" == "--dry-run" ]]; then
    if ! target="$(render_target "$tool")"; then
      return 2
    fi
    info "Would render ($tool): $target"
  fi

  python3 "$RENDER_HELPER" "${render_args[@]}"
}

cmd_pull() {
  local dry_run=false
  [[ "${1:-}" == "--dry-run" ]] && dry_run=true

  require_renderer || return 1

  if [[ -z "$HOST" ]]; then
    info "No host profile selected, nothing to pull."
    return 0
  fi

  if ! $dry_run && ! command -v ollama >/dev/null 2>&1; then
    err "ollama is not on PATH; cannot pull the $HOST models"
    return 1
  fi

  local profile="$HOSTS_DIR/$HOST$HOST_PROFILE_SUFFIX"
  local models
  if ! models="$(python3 "$RENDER_HELPER" --pull --host "$HOST")"; then
    err "Cannot read the pull entries from $profile"
    return 1
  fi

  info "Pulling ollama models from $profile..."
  local model
  while IFS= read -r model; do
    [[ -z "$model" ]] && continue
    if $dry_run; then
      info "Would pull: $model"
    else
      info "Pulling: $model"
      ollama pull "$model"
    fi
  done <<< "$models"
  $dry_run || info "All models pulled."
}

# Render and install every tool's config, one tool at a time through
# `render_one`, so the render and link paths install the same way. Args:
# [--dry-run]
# --check reports drift and exits 1; a compose, validate, verify, or IO error
# exits 2.
cmd_render() {
  local mode="${1:-}"
  local tool rc status=0

  require_renderer || return 1

  # --check wins over --dry-run: both print the same diff, but only --check
  # sets the exit code.
  $CHECK && mode="--check"

  for tool in "${RENDER_TOOLS[@]}"; do
    render_one "$tool" "$mode" && continue
    rc=$?
    [[ $rc -eq 2 ]] && return 2
    status=1
  done
  return $status
}

# Group member name of a source entry: its basename without a .md suffix.
entry_group_name() {
  printf '%s\n' "${1%.md}"
}

# Canonicalize the parent directory, then append the base name, so a target
# that no longer exists still compares equal to its intended path.
canon_path() {
  local p="$1" dir base
  dir="$(dirname "$p")"
  base="$(basename "$p")"
  if [[ -d "$dir" ]]; then
    printf '%s/%s\n' "$(cd "$dir" && pwd -P)" "$base"
  else
    printf '%s\n' "$p"
  fi
}

# Link every entry of a source directory into a real destination directory,
# one symlink per entry. Args: <tool_name> <src> <dst> [--dry-run]
# Honors the global SELECT_ALL / SELECTED skill selection.
link_entries() {
  local tool="$1"
  local src="$2"
  local dst="$3"
  local dry_run="${4:-}"
  local entry name target key replace_symlink=false src_canon own
  src_canon="$(canon_path "$src")"

  if [[ -L "$dst" ]]; then
    replace_symlink=true
    warn "Replacing whole-directory symlink with a real directory: $dst"
    if [[ "$dry_run" != "--dry-run" ]]; then
      rm "$dst"
    fi
  elif [[ -e "$dst" && ! -d "$dst" ]]; then
    warn "Existing file at $dst (not a directory). Backing up to ${dst}.bak"
    if [[ "$dry_run" == "--dry-run" ]]; then
      info "Would back up: $dst -> ${dst}.bak"
    else
      mv "$dst" "${dst}.bak"
    fi
  fi

  if [[ ! -d "$dst" ]]; then
    if [[ "$dry_run" == "--dry-run" ]]; then
      info "Would create directory: $dst"
    else
      mkdir -p "$dst"
    fi
  fi

  for entry in "$src"/*; do
    [[ -e "$entry" || -L "$entry" ]] || continue
    name="$(basename "$entry")"
    key="$(entry_group_name "$name")"
    target="$dst/$name"

    if ! $SELECT_ALL && [[ -z "${SELECTED[$key]:-}" ]]; then
      info "Skipping ($tool, not in selected group): $target"
      continue
    fi

    if [[ -L "$target" ]] && \
       [[ "$(canon_path "$(readlink "$target")")" == "$(canon_path "$entry")" ]]; then
      info "Already linked ($tool): $target -> $entry"
      continue
    fi

    # A symlink whose canonical target lies under the source directory is one
    # of ours, even when it is broken or was created through another path form.
    own=false
    if [[ -L "$target" ]]; then
      case "$(canon_path "$(readlink "$target")")" in
        "$src_canon"/*) own=true ;;
      esac
    fi

    # In a dry-run migration the old symlink is still in place, so entries seen
    # through it are not real destination entries to back up.
    if ! $replace_symlink && ! $own && [[ -e "$target" || -L "$target" ]]; then
      warn "Existing entry at $target (not our symlink). Backing up to ${target}.bak"
      if [[ "$dry_run" == "--dry-run" ]]; then
        info "Would back up: $target -> ${target}.bak"
      else
        mv "$target" "${target}.bak"
      fi
    fi

    if [[ "$dry_run" == "--dry-run" ]]; then
      info "Would link ($tool): $target -> $entry"
    else
      ln -sfn "$entry" "$target"
      info "Linked ($tool): $target -> $entry"
    fi
  done

  if $replace_symlink && [[ "$dry_run" == "--dry-run" ]]; then
    return 0
  fi

  # Remove our links whose entry is no longer selected, or whose target was
  # deleted or renamed upstream. Foreign links and real files are never touched.
  for target in "$dst"/*; do
    [[ -L "$target" ]] || continue
    case "$(canon_path "$(readlink "$target")")" in
      "$src_canon"/*) ;;
      *) continue ;;
    esac
    name="$(basename "$target")"
    key="$(entry_group_name "$name")"
    if ! $SELECT_ALL && [[ -z "${SELECTED[$key]:-}" ]]; then
      warn "Removing link not in selected group: $target"
      if [[ "$dry_run" == "--dry-run" ]]; then
        info "Would remove: $target"
      else
        rm "$target"
      fi
      continue
    fi
    [[ -e "$target" ]] && continue
    warn "Removing stale link (target gone): $target"
    if [[ "$dry_run" == "--dry-run" ]]; then
      info "Would remove: $target"
    else
      rm "$target"
    fi
  done
}

# Link one src|dst|type entry. Args: <tool_name> <src> <dst> <type> [--dry-run]
# A render entry carries neither a source nor a destination; it dispatches to
# the renderer for that one tool.
link_one() {
  local tool="$1"
  local src="$2"
  local dst="$3"
  local type="$4"
  local dry_run="${5:-}"

  if [[ "$type" == "$RENDER_ENTRY_PREFIX"* ]]; then
    render_one "${type#"$RENDER_ENTRY_PREFIX"}" "$dry_run"
    return $?
  fi

  if [[ "$type" == "entries" ]]; then
    if [[ ! -e "$src" && ! -L "$src" ]]; then
      if [[ "$dry_run" == "--dry-run" ]]; then
        info "Would create source dir: $src"
        return 0
      fi
      mkdir -p "$src"
    fi
    link_entries "$tool" "$src" "$dst" "$dry_run"
    return 0
  fi

  local is_dir=false
  [[ "$type" == "dir" ]] && is_dir=true

  # A dir source is created in-repo if missing so the symlink always resolves.
  if $is_dir && [[ ! -e "$src" && ! -L "$src" ]]; then
    if [[ "$dry_run" == "--dry-run" ]]; then
      info "Would create source dir: $src"
    else
      mkdir -p "$src"
    fi
  elif [[ ! -e "$src" && ! -L "$src" ]]; then
    err "Source not found for $tool: $src"
    return 1
  fi

  if [[ -L "$dst" && "$(readlink "$dst")" == "$src" ]]; then
    info "Already linked ($tool): $dst -> $src"
    return 0
  fi

  if [[ -e "$dst" || -L "$dst" ]]; then
    if [[ -L "$dst" ]]; then
      warn "Existing symlink at $dst (not pointing to $src). Replacing."
      if [[ "$dry_run" == "--dry-run" ]]; then
        info "Would remove symlink: $dst"
      else
        rm "$dst"
      fi
    else
      warn "Existing file/directory at $dst (not a symlink). Backing up to ${dst}.bak"
      if [[ "$dry_run" == "--dry-run" ]]; then
        info "Would back up: $dst -> ${dst}.bak"
        return 0
      fi
      mv "$dst" "${dst}.bak"
    fi
  fi

  if [[ "$dry_run" == "--dry-run" ]]; then
    info "Would link ($tool): $dst -> $src"
  else
    mkdir -p "$(dirname "$dst")"
    ln -sfn "$src" "$dst"
    info "Linked ($tool): $dst -> $src"
  fi
}

# Link one tool. Args: <tool_name> [--dry-run]
# A renderer error (2) stops the tool before the rest of its entries are
# linked: a config that cannot be composed or verified leaves no half install.
link_tool() {
  local tool="$1"
  local dry_run="${2:-}"

  local pairs rc status=0
  if ! pairs="$(resolve_tool "$tool")"; then
    return 1
  fi

  while IFS= read -r pair; do
    [[ -z "$pair" ]] && continue
    local src dst type
    IFS='|' read -r src dst type <<< "$pair"
    link_one "$tool" "$src" "$dst" "$type" "$dry_run" && continue
    rc=$?
    [[ $rc -eq 2 ]] && return 2
    status=1
  done <<< "$pairs"

  return $status
}

# Parse a comma-separated tool list into an array.
parse_tools() {
  local spec="$1"
  TOOLS=()
  IFS=',' read -r -a parts <<< "$spec"
  for t in "${parts[@]}"; do
    t="${t// /}"  # trim spaces
    [[ -z "$t" ]] && continue
    TOOLS+=("$t")
  done
  if [[ ${#TOOLS[@]} -eq 0 ]]; then
    err "No tools specified."
    return 1
  fi
}

# True if a member name exists in any skill or command source directory.
member_exists() {
  local name="$1" dir entry base
  for dir in "${SKILL_MEMBER_DIRS[@]}"; do
    [[ -d "$dir" ]] || continue
    for entry in "$dir"/*; do
      [[ -e "$entry" || -L "$entry" ]] || continue
      base="$(basename "$entry")"
      if [[ "$base" == "$name" || "$base" == "$name.md" ]]; then
        return 0
      fi
    done
  done
  return 1
}

# Resolve a comma-separated group spec into SELECT_ALL / SELECTED.
# Errors on an unknown group, an empty name, or a missing member.
parse_skill_groups() {
  local spec="$1" part name member rest has_all=false name_count=0
  local -a names others members
  rest="$spec"
  while :; do
    part="${rest%%,*}"
    name="${part// /}"
    if [[ -z "$name" ]]; then
      err "Empty skill group name in: '$spec'"
      return 1
    fi
    names+=("$name")
    name_count=$((name_count+1))
    [[ "$name" == "all" ]] || others+=("$name")
    [[ "$rest" == *,* ]] || break
    rest="${rest#*,}"
  done
  if [[ $name_count -eq 0 ]]; then
    err "Empty skill group name."
    return 1
  fi

  for name in "${names[@]}"; do
    [[ "$name" == "all" ]] && has_all=true
  done
  if $has_all && [[ -n "${others[*]:-}" ]]; then
    err "Skill group 'all' cannot be combined with another group: $spec"
    return 1
  fi
  if $has_all; then
    read -r -a members <<< "$SKILL_GROUPS_ALL"
    for member in "${members[@]}"; do
      if ! member_exists "$member"; then
        err "Skill group 'all' references missing member: $member"
        return 1
      fi
    done
    SELECT_ALL=true
    return 0
  fi

  for name in "${names[@]}"; do
    if [[ -z "${SKILL_GROUPS[$name]:-}" ]]; then
      err "Unknown skill group: $name (available: core, web, all)"
      return 1
    fi
    read -r -a members <<< "${SKILL_GROUPS[$name]}"
    for member in "${members[@]}"; do
      if ! member_exists "$member"; then
        err "Skill group '$name' references missing member: $member"
        return 1
      fi
      SELECTED[$member]=1
    done
  done
}

# Select groups from --group, then SKILL_GROUP, then the default (all).
resolve_skill_groups() {
  local spec=""
  SELECT_ALL=false
  SELECTED=()
  if $GROUP_FLAG_SET; then
    spec="$GROUP_SPEC"
  elif [[ -v SKILL_GROUP ]]; then
    spec="$SKILL_GROUP"
  else
    SELECT_ALL=true
    return 0
  fi
  parse_skill_groups "$spec"
}

# Select the host profile from --host, then HOST_PROFILE, then none. No host
# means general-only: no provider and no model, so each tool uses its default.
# `--host none` is the same as omitting it. Errors when the profile is missing.
resolve_host() {
  local profile
  HOST=""
  HOST_DOWNGRADE=false
  if $HOST_FLAG_SET; then
    HOST="$HOST_SPEC"
  elif [[ -v HOST_PROFILE ]]; then
    HOST="$HOST_PROFILE"
  fi
  if [[ "$HOST" == "$HOST_NONE" ]]; then
    HOST=""
    HOST_DOWNGRADE=true
  fi
  if [[ -z "$HOST" ]]; then
    return 0
  fi
  profile="$HOSTS_DIR/$HOST$HOST_PROFILE_SUFFIX"
  if [[ ! -f "$profile" ]]; then
    err "Unknown host: $HOST (no host profile at $profile)"
    return 1
  fi
}

# Host flags for the renderer. An explicit `none` is passed through so a host
# install can be downgraded on purpose; with no flag at all the renderer refuses
# to drop a host that is already installed.
host_render_args() {
  if [[ -n "$HOST" ]]; then
    printf -- '%s\n%s\n' --host "$HOST"
  elif $HOST_DOWNGRADE; then
    printf -- '%s\n%s\n' --host "$HOST_NONE"
  fi
}

cmd_list_groups() {
  local group groups_members
  local -a members
  for group in core web; do
    groups_members="${SKILL_GROUPS[$group]}"
    read -r -a members <<< "$groups_members"
    printf '%s  %d  %s\n' "$group" "${#members[@]}" "$groups_members"
  done
  read -r -a members <<< "$SKILL_GROUPS_ALL"
  printf '%s  %d  %s\n' all "${#members[@]}" "$SKILL_GROUPS_ALL"
}

cmd_link() {
  local dry_run="${1:-}"
  local tool_spec="${LINK_TOOLS:-opencode}"

  require_renderer || return 1
  parse_tools "$tool_spec" || return 1

  local rc failed=0
  local opencode_linked=false
  for tool in "${TOOLS[@]}"; do
    if link_tool "$tool" "$dry_run"; then
      if [[ "$tool" == "opencode" && "$dry_run" != "--dry-run" ]]; then
        opencode_linked=true
      fi
    else
      rc=$?
      [[ $rc -eq 2 ]] && return 2
      failed=$((failed+1))
    fi
  done

  # Only run the LSP check on a real (non-dry-run) opencode link
  if [[ "$opencode_linked" == "true" ]]; then
    check_lsp_deps
  fi

  [[ $failed -gt 0 ]] && return 1
  return 0
}

cmd_all() {
  local dry_run="${1:-}"

  cmd_pull "$dry_run"
  cmd_link "$dry_run"
}

# Sync opencode agent changes into the Claude Code and Codex mirrors.
# All arguments pass through to scripts/sync-agents.py. With no arguments it
# runs a drift report, which exits 1 when a mirror has drifted. A global
# --dry-run before the `sync` token is honored by forwarding it to the helper.
cmd_sync() {
  local helper="$SCRIPT_DIR/scripts/sync-agents.py"
  if [[ ! -f "$helper" ]]; then
    err "Sync helper not found: $helper"
    return 1
  fi
  if ! command -v python3 >/dev/null 2>&1; then
    err "python3 is required for sync (needs the tomllib module, Python 3.11+)"
    return 1
  fi
  if [[ $# -eq 0 ]]; then
    set -- check --all
  fi
  # Accept `sync --dry-run apply ...` as sugar for `sync apply ... --dry-run`;
  # the helper only reads the flag after the subcommand.
  if [[ "$1" == "--dry-run" ]]; then
    set -- "${@:2}" --dry-run
  fi
  # `setup.sh --dry-run sync apply ...` must not write. Inject the flag the
  # helper expects, after the subcommand, if the user did not already.
  if $DRY_RUN && [[ "$1" == "apply" ]]; then
    local has_flag=false
    for arg in "$@"; do
      [[ "$arg" == "--dry-run" ]] && has_flag=true
    done
    if ! $has_flag; then
      set -- apply --dry-run "${@:2}"
    fi
  fi
  python3 "$helper" "$@"
}

# --- arg parsing ---
DRY_RUN=false
CHECK=false
COMMAND=""
LINK_TOOLS=""
SYNC_ARGS=()
GROUP_SPEC=""
GROUP_FLAG_SET=false
HOST_SPEC=""
HOST_FLAG_SET=false

ARGS=("$@")
i=0
while [[ $i -lt ${#ARGS[@]} ]]; do
  arg="${ARGS[$i]}"
  # Once `help` is seen, ignore the rest: `help sync` still prints help.
  if [[ "$COMMAND" == "help" ]]; then
    i=$((i+1))
    continue
  fi
  # Everything after the `sync` token belongs to the helper, including flags
  # like --dry-run that setup.sh would otherwise interpret for itself.
  if [[ "$COMMAND" == "sync" ]]; then
    SYNC_ARGS+=("$arg")
    i=$((i+1))
    continue
  fi
  case "$arg" in
    --dry-run) DRY_RUN=true ;;
    --check) CHECK=true ;;
    -h|--help) COMMAND="help" ;;
    --host)
      if $HOST_FLAG_SET; then
        err "Unexpected extra --host argument"
        usage; exit 1
      fi
      i=$((i+1))
      if [[ $i -ge ${#ARGS[@]} ]]; then
        err "--host needs a value"
        usage; exit 1
      fi
      HOST_SPEC="${ARGS[$i]}"
      HOST_FLAG_SET=true
      ;;
    --host=*)
      if $HOST_FLAG_SET; then
        err "Unexpected extra --host argument"
        usage; exit 1
      fi
      HOST_SPEC="${arg#--host=}"
      HOST_FLAG_SET=true
      ;;
    --group)
      if $GROUP_FLAG_SET; then
        err "Unexpected extra --group argument"
        usage; exit 1
      fi
      i=$((i+1))
      if [[ $i -ge ${#ARGS[@]} ]]; then
        err "--group needs a value"
        usage; exit 1
      fi
      GROUP_SPEC="${ARGS[$i]}"
      GROUP_FLAG_SET=true
      ;;
    --group=*)
      if $GROUP_FLAG_SET; then
        err "Unexpected extra --group argument"
        usage; exit 1
      fi
      GROUP_SPEC="${arg#--group=}"
      GROUP_FLAG_SET=true
      ;;
    pull|render|link|all|list-groups|sync|help) COMMAND="$arg" ;;
    *)
      # First non-command, non-flag arg is the optional tool list for link/all
      if [[ -z "$COMMAND" ]]; then
        err "Unknown argument: $arg"
        usage; exit 1
      fi
      if [[ "$COMMAND" == "link" || "$COMMAND" == "all" ]]; then
        if [[ -n "$LINK_TOOLS" ]]; then
          err "Unexpected extra argument: $arg"
          usage; exit 1
        fi
        LINK_TOOLS="$arg"
      else
        err "Unknown argument: $arg"
        usage; exit 1
      fi
      ;;
  esac
  i=$((i+1))
done

: "${COMMAND:=all}"

# --check reports drift and is meaningful only for render; on any other command
# it would install or pull while saying nothing.
if $CHECK && [[ "$COMMAND" != "render" ]]; then
  err "--check is only valid with render (it reports drift and exits 1)"
  exit 1
fi

# Host selection applies to the commands that render or pull; list-groups,
# sync, and help ignore --host. Group selection only applies to link and all.
if [[ "$COMMAND" == "render" || "$COMMAND" == "link" || \
      "$COMMAND" == "pull" || "$COMMAND" == "all" ]]; then
  resolve_host || exit 1
fi
if [[ "$COMMAND" == "link" || "$COMMAND" == "all" ]]; then
  resolve_skill_groups || exit 1
fi

DRY_FLAG=""
$DRY_RUN && DRY_FLAG="--dry-run"

case "$COMMAND" in
  help)  usage ;;
  pull)  cmd_pull "$DRY_FLAG" ;;
  render) cmd_render "$DRY_FLAG" ;;
  link)  cmd_link "$DRY_FLAG" ;;
  list-groups) cmd_list_groups ;;
  sync)  cmd_sync "${SYNC_ARGS[@]+"${SYNC_ARGS[@]}"}" ;;
  all)   cmd_all "$DRY_FLAG" ;;
esac
