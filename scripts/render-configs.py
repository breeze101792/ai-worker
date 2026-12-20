#!/usr/bin/env python3
"""Compose each AI tool's config from a general source and an optional host profile.

opencode/opencode.jsonc, claude/settings.json, and codex/config.toml are the
general sources: no provider and no model, so a tool falls back to its own
default. hosts/<NAME>.jsonc carries what only one machine knows — the models to
pull, the provider to route to, the model to select. This script checks the host
profile's structure, merges the two, validates the result, and installs it, or
reports drift against what is installed.

Every target is replaced atomically. A target that is a symlink into the repo
today is replaced by a regular file, never written through.

Every generated target says so: opencode and codex carry a marker comment as
their first line, and claude/settings.json records a `_generated` key because
JSON allows no comment. `--print-marker TOOL` prints that identifying substring,
so a caller can tell a generated target from one the user wrote.

`--check` and `--dry-run` compose every target, print a unified diff, and write
nothing at all — no target and no backup. A diff masks the value of a
credential-looking key and any value that starts with a known secret prefix; the
installed file itself is never masked.

In install mode `--backup-if-foreign` renames a foreign regular file aside just
before it is replaced, to <target>.bak, then <target>.bak.1, <target>.bak.2, and
so on, so a later foreign install never overwrites an earlier backup; a symlink
is replaced in place and its target is left untouched, and an already generated
file gets no backup.

`--verify` loads the composed opencode config with the real `opencode` binary
before anything is installed, and fails when the binary errors or reports a
value it cannot use. The binary runs in a scratch directory used as its cwd,
with its own XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_CACHE_HOME, and XDG_STATE_HOME,
so it writes nothing into the invoking user's state.

A string in a host profile may name an environment variable as `${NAME}`, which
is replaced from the environment when the profile is loaded. Every section
expands, including nested ones; an unset or empty variable is an error that
names the profile, the key path, and the variable, never the value. The general
sources are never expanded.

A render with no host profile refuses to replace a target that was generated
from one: pass the same `--host NAME` to keep it, or `--host none` to downgrade
deliberately.

Requires Python 3.11+ for `tomllib`.

Usage:
    render-configs.py [--host NAME] [--repo DIR] [--custom-dir DIR]
                      [--check | --dry-run | --verify]
                      [--backup-if-foreign] [TOOL...]
    render-configs.py --pull [--host NAME] [--repo DIR]
    render-configs.py --print-target TOOL
    render-configs.py --print-marker TOOL

A standalone custom overlay folder, read for the Codex prompt only, resolves
`--custom-dir`, then `CUSTOM_LLM_DIR`, then `<repo>/../custom_llm`. When it holds
an `AGENTS.md`, the composed `developer_instructions` is the general value, one
blank line, then the trimmed overlay text, written as one TOML string. The
overlay is part of `--check` and `--dry-run` drift.

TOOL is opencode, claude, or codex; the default is all three in that order.
`--host none`, or no `--host`, composes the general source alone. `--pull`
prints the host profile's pull entries. `--print-target` and `--print-marker`
print one tool's target path or generated marker and exit.

`--verify` alone composes, verifies the opencode target, and installs nothing.
With `--backup-if-foreign` it verifies, then backs up, then installs.

A host profile is checked before anything is composed. Only `pull`, `opencode`,
`claude`, and `codex` may appear at the top level; `pull` is a list of strings;
`claude` holds only `env`, a string-to-string map; `codex` holds string,
integer, and boolean scalars plus a `model_providers` table of tables;
`opencode` holds only `model`, `provider`, and `policies`, because everything
else belongs in the general source. A violation prints its path and exits 2.

Exit codes: 0 success, 1 drift under `--check`, 2 compose, validate, verify, or
IO error.
"""

from __future__ import annotations

import argparse
import copy
import difflib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SETUP_LABEL = "setup.sh"
SCRIPT_LABEL = "scripts/render-configs.py"
TOOLS = ("opencode", "claude", "codex")
SOURCE_FILES = {
    "opencode": Path("opencode/opencode.jsonc"),
    "claude": Path("claude/settings.json"),
    "codex": Path("codex/config.toml"),
}
TARGET_FILES = {
    "opencode": "~/.config/opencode/opencode.jsonc",
    "claude": "~/.claude/settings.json",
    "codex": "~/.codex/config.toml",
}
# A generated target can carry a host's credential: opencode's provider options
# may hold an apiKey or an Authorization header, and claude/settings.json holds
# the auth token. Only their owner reads those; codex carries no secret.
TARGET_MODES = {"opencode": 0o600, "claude": 0o600, "codex": 0o644}
HOSTS_DIR = "hosts"
GENERAL_ONLY = "none"
# The standalone custom overlay folder, read for the Codex prompt text.
# `setup.sh` passes its resolved folder as --custom-dir; otherwise the
# environment and then the default sibling path decide.
CUSTOM_DIR_ENV = "CUSTOM_LLM_DIR"
CUSTOM_DIR_NAME = "custom_llm"
CUSTOM_PROMPT_NAME = "AGENTS.md"
CODEX_DEVELOPER_KEY = "developer_instructions"
DEVELOPER_ASSIGNMENT = re.compile(rf"^\s*{CODEX_DEVELOPER_KEY}\s*=")
CODEX_MARKER = "# @@HOST_SCALARS@@"
CODEX_NO_HOST_NOTE = (
    "# no host profile: Codex uses its own default provider and model"
)
PROVIDER_TABLE = "model_providers"
GENERATED_KEY = "_generated"
BACKUP_SUFFIX = ".bak"
BARE_KEY = re.compile(r"[A-Za-z0-9_-]+")
TEMP_PREFIX = ".render-"
# The host a generated marker names: `hosts/<NAME>.jsonc` in its source label.
HOST_MARKER = re.compile(rf"{HOSTS_DIR}/(?P<host>[^/\s\"]+)\.jsonc")
# An environment reference in a host profile string.
ENV_REFERENCE = re.compile(r"\$\{(?P<name>[A-Za-z_][A-Za-z0-9_]*)\}")

# Host profile structure. A key outside these sets is a mistake in the profile,
# not a new setting: everything else belongs in the general source.
HOST_KEYS = ("pull", "opencode", "claude", "codex")
OPENCODE_KEYS = ("model", "provider", "policies")
CLAUDE_KEYS = ("env",)

# The substring that identifies a generated target. `--print-marker` prints it,
# a backup decision looks for it, and every composer writes it first. Claude
# Code records it as a `_generated` key because JSON allows no comment.
MARKER_PREFIXES = {
    "opencode": f"// generated by {SCRIPT_LABEL}",
    "claude": f'"{GENERATED_KEY}": "{SCRIPT_LABEL}',
    "codex": f"# generated by {SCRIPT_LABEL}",
}

# A diff line hides a value that looks like a credential, by key name or by the
# shape of the value itself: a provider's `headers.Authorization` is a secret
# even though no key in the path says "token", and a bare `sk-…` is a secret
# whatever it is called.
SECRET_KEY = re.compile(
    r"token|secret|api[-_]?key|apikey|auth(?:orization)?|bearer|credential|passw",
    re.IGNORECASE,
)
SECRET_VALUE = re.compile(r"^(?:sk-|Bearer |ghp_|xox)")
SECRET_ASSIGNMENTS = (
    re.compile(
        r'(?P<head>"(?P<key>[^"]+)"[ \t]*:[ \t]*)'
        r'"(?P<value>(?:[^"\\]|\\.)*)"'
    ),
    re.compile(
        r'(?P<head>(?P<key>[A-Za-z0-9_-]+|"[^"]+")[ \t]*=[ \t]*)'
        r'"(?P<value>(?:[^"\\]|\\.)*)"'
    ),
)
MASKED_VALUE = '"***"'

# Verification against the real binary. opencode exits 0 on a config it silently
# repairs, so a rejection it logs against our own file counts as a failure too.
# `--print-logs` is what makes that log reach us at all; without it the command
# exits 0 and says nothing, whatever the config says.
VERIFY_TOOL = "opencode"
VERIFY_COMMAND = ("debug", "config", "--standalone", "--print-logs")
VERIFY_CONFIG_NAME = "opencode.jsonc"
VERIFY_CONFIG_ENV = "OPENCODE_CONFIG_DIR"
# The binary keeps its database, logs, and cache under the XDG directories of
# whoever invokes it; pointing them at the scratch tree keeps a render from
# touching a live opencode install.
VERIFY_XDG_DIRS = (
    ("XDG_CONFIG_HOME", "config"),
    ("XDG_DATA_HOME", "data"),
    ("XDG_CACHE_HOME", "cache"),
    ("XDG_STATE_HOME", "state"),
)
VERIFY_TIMEOUT = 30
VERIFY_OUTPUT_LINES = 20
VERIFY_DIAGNOSTIC = "configuration normalization diagnostic"
# `kind=unsupported` is a setting this opencode version no longer reads, which
# is not an error; `kind=invalid` is a value it cannot use.
VERIFY_REJECTION = "kind=invalid"

EXIT_OK = 0
EXIT_DRIFT = 1
EXIT_ERROR = 2


class ConfigError(Exception):
    """A source, host profile, or target cannot be composed or installed."""


@dataclass(frozen=True)
class Rendered:
    tool: str
    text: str
    target: Path


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"{path}: {exc.strerror}") from None


def write_atomic(target: Path, text: str, mode: int) -> None:
    """Replace `target` with `text` in one rename; never write through a link."""
    target.parent.mkdir(parents=True, exist_ok=True)
    handle, tmp = tempfile.mkstemp(dir=target.parent, prefix=TEMP_PREFIX)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, target)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def strip_comments(text: str) -> str:
    """Drop // and /* */ comments, leaving every string literal intact."""
    out: list[str] = []
    in_string = False
    index = 0
    length = len(text)
    while index < length:
        char = text[index]
        if in_string:
            out.append(char)
            if char == "\\" and index + 1 < length:
                out.append(text[index + 1])
                index += 2
                continue
            if char == '"':
                in_string = False
            index += 1
            continue
        if char == '"':
            in_string = True
            out.append(char)
            index += 1
            continue
        if text.startswith("//", index):
            end = text.find("\n", index)
            index = length if end < 0 else end
            continue
        if text.startswith("/*", index):
            end = text.find("*/", index + 2)
            if end < 0:
                raise ValueError("unterminated /* comment")
            out.append("\n" * text.count("\n", index, end))
            index = end + 2
            continue
        out.append(char)
        index += 1
    if in_string:
        raise ValueError("unterminated string")
    return "".join(out)


def strip_trailing_commas(text: str) -> str:
    """Drop a comma that is followed only by whitespace and a closing brace."""
    out: list[str] = []
    in_string = False
    index = 0
    length = len(text)
    while index < length:
        char = text[index]
        if in_string:
            out.append(char)
            if char == "\\" and index + 1 < length:
                out.append(text[index + 1])
                index += 2
                continue
            if char == '"':
                in_string = False
            index += 1
            continue
        if char == '"':
            in_string = True
            out.append(char)
            index += 1
            continue
        if char == ",":
            look = index + 1
            while look < length and text[look] in " \t\r\n":
                look += 1
            if look < length and text[look] in "}]":
                index += 1
                continue
        out.append(char)
        index += 1
    return "".join(out)


def parse_jsonc(text: str) -> Any:
    """Parse JSONC: comments and trailing commas are not part of JSON."""
    return json.loads(strip_trailing_commas(strip_comments(text)))


def load_jsonc(path: Path) -> Any:
    try:
        return parse_jsonc(read_text(path))
    except ValueError as exc:
        raise ConfigError(f"{path}: {exc}") from None


def deep_merge(base: Any, override: Any) -> Any:
    """Merge `override` into `base`: dicts recurse, all else replaces."""
    if not isinstance(base, dict) or not isinstance(override, dict):
        return copy.deepcopy(override)
    merged = copy.deepcopy(base)
    for key, value in override.items():
        merged[key] = (
            deep_merge(merged[key], value) if key in merged else copy.deepcopy(value)
        )
    return merged


def source_label(tool: str, host_name: str | None) -> str:
    source = SOURCE_FILES[tool].as_posix()
    if host_name is None:
        return f"{source} (no host profile)"
    return f"{source} + {HOSTS_DIR}/{host_name}.jsonc"


def marker_line(tool: str, host_name: str | None) -> str:
    """The identifying first line of an opencode or codex target."""
    return f"{MARKER_PREFIXES[tool]} from {source_label(tool, host_name)} — do not edit"


def marker_value(host_name: str | None) -> str:
    """The `_generated` value that marks a claude target."""
    return f"{SCRIPT_LABEL} from {source_label('claude', host_name)} — do not edit"


def is_generated(tool: str, text: str) -> bool:
    """True when `text` was written by this script rather than by the user."""
    if tool == "claude":
        return MARKER_PREFIXES["claude"] in text
    return text.split("\n", 1)[0].startswith(MARKER_PREFIXES[tool])


def marker_source(tool: str, text: str) -> str:
    """The line of `text` that carries the generated marker."""
    if tool != "claude":
        return text.split("\n", 1)[0]
    for line in text.splitlines():
        if MARKER_PREFIXES["claude"] in line:
            return line
    return ""


def installed_host(tool: str, text: str) -> str | None:
    """The host profile `text` was rendered from, or None for a hostless target."""
    if not is_generated(tool, text):
        return None
    match = HOST_MARKER.search(marker_source(tool, text))
    return match.group("host") if match else None


def refuse_downgrade(item: Rendered, current: str) -> None:
    """Reject a hostless render over a target that a host profile generated."""
    host = installed_host(item.tool, current)
    if host is None:
        return
    raise ConfigError(
        f"{item.tool}: {item.target} was rendered from {HOSTS_DIR}/{host}.jsonc;"
        f" re-run with --host {host} to keep it, or"
        f" with --host {GENERAL_ONLY} to downgrade deliberately"
    )


def expect_object(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ConfigError(f"{path}: must be an object")
    return value


def expect_string(value: Any, path: str) -> None:
    if not isinstance(value, str):
        raise ConfigError(f"{path}: must be a string")


def expect_scalar(value: Any, path: str) -> None:
    """A TOML value this script knows how to emit."""
    if not isinstance(value, (str, int, bool)):
        raise ConfigError(f"{path}: must be a string, integer, or boolean")


def reject_unknown(
    mapping: dict[str, Any], allowed: tuple[str, ...], path: str
) -> None:
    prefix = f"{path}." if path else ""
    for key in mapping:
        if key not in allowed:
            raise ConfigError(
                f"{prefix}{key}: unknown key (allowed: {', '.join(allowed)})"
            )


def check_pull(value: Any) -> None:
    if not isinstance(value, list):
        raise ConfigError("pull: must be a list of model names")
    for index, entry in enumerate(value):
        expect_string(entry, f"pull[{index}]")


def check_claude(value: Any) -> None:
    section = expect_object(value, "claude")
    reject_unknown(section, CLAUDE_KEYS, "claude")
    if "env" not in section:
        return
    env = expect_object(section["env"], "claude.env")
    for key, entry in env.items():
        expect_string(entry, f"claude.env.{key}")


def check_codex(value: Any) -> None:
    section = expect_object(value, "codex")
    for key, entry in section.items():
        path = f"codex.{key}"
        if key == PROVIDER_TABLE:
            check_codex_providers(entry, path)
            continue
        expect_scalar(entry, path)


def check_codex_providers(value: Any, path: str) -> None:
    for provider_id, table in expect_object(value, path).items():
        table_path = f"{path}.{provider_id}"
        for key, entry in expect_object(table, table_path).items():
            expect_scalar(entry, f"{table_path}.{key}")


def check_opencode(value: Any) -> None:
    section = expect_object(value, "opencode")
    reject_unknown(section, OPENCODE_KEYS, "opencode")
    if "model" in section:
        expect_string(section["model"], "opencode.model")
    if "provider" in section:
        expect_object(section["provider"], "opencode.provider")
    if "policies" not in section:
        return
    policies = section["policies"]
    if not isinstance(policies, list):
        raise ConfigError("opencode.policies: must be a list of objects")
    for index, entry in enumerate(policies):
        expect_object(entry, f"opencode.policies[{index}]")


def validate_host(host: dict[str, Any]) -> None:
    """Reject a host profile whose shape would install a broken config."""
    reject_unknown(host, HOST_KEYS, "")
    if "pull" in host:
        check_pull(host["pull"])
    if "opencode" in host:
        check_opencode(host["opencode"])
    if "claude" in host:
        check_claude(host["claude"])
    if "codex" in host:
        check_codex(host["codex"])


def expand_string(text: str, path: str, profile: Path) -> str:
    """Replace each `${NAME}` in one host profile string from the environment."""

    def substitute(match: re.Match[str]) -> str:
        name = match.group("name")
        value = os.environ.get(name)
        if not value:
            raise ConfigError(
                f"host: {profile}: {path}: ${{{name}}} is not set in the"
                " environment"
            )
        return value

    return ENV_REFERENCE.sub(substitute, text)


def expand_value(value: Any, path: str, profile: Path) -> Any:
    """Expand environment references in a host profile value of any shape."""
    if isinstance(value, str):
        return expand_string(value, path, profile)
    if isinstance(value, list):
        return [
            expand_value(entry, f"{path}[{index}]", profile)
            for index, entry in enumerate(value)
        ]
    if isinstance(value, dict):
        return expand_object(value, path, profile)
    return value


def expand_object(
    mapping: dict[str, Any], prefix: str, profile: Path
) -> dict[str, Any]:
    return {
        key: expand_value(entry, f"{prefix}.{key}" if prefix else key, profile)
        for key, entry in mapping.items()
    }


def host_section(name: str, host: dict[str, Any] | None) -> dict[str, Any]:
    if host is None:
        return {}
    section = host.get(name)
    if section is None:
        return {}
    if not isinstance(section, dict):
        raise ConfigError(f"host: section `{name}` must be an object")
    return section


def compose_opencode(
    general: dict[str, Any], section: dict[str, Any], host_name: str | None
) -> str:
    merged = deep_merge(general, section)
    header = marker_line("opencode", host_name)
    return f"{header}\n{json.dumps(merged, indent=2, ensure_ascii=False)}\n"


def compose_claude(
    general: dict[str, Any], section: dict[str, Any], host_name: str | None
) -> str:
    # The host profile is validated to hold nothing but `env`, so the merge
    # carries every key it has.
    merged = deep_merge(general, section)
    merged[GENERATED_KEY] = marker_value(host_name)
    return json.dumps(merged, indent=2, ensure_ascii=False) + "\n"


def toml_quote(text: str) -> str:
    """Quote for TOML; JSON escapes are a valid subset of TOML's."""
    return json.dumps(text, ensure_ascii=False)


def toml_key(key: str) -> str:
    return key if BARE_KEY.fullmatch(key) else toml_quote(key)


def toml_value(key: str, value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return json.dumps(value)
    if isinstance(value, str):
        return toml_quote(value)
    raise ConfigError(f"host: `codex.{key}` has an unsupported TOML value: {value!r}")


def toml_assignment(key: str, value: Any) -> str:
    return f"{toml_key(key)} = {toml_value(key, value)}"


def codex_host_block(section: dict[str, Any]) -> list[str]:
    providers = section.get(PROVIDER_TABLE) or {}
    block = [
        toml_assignment(key, value)
        for key, value in section.items()
        if key != PROVIDER_TABLE
    ]
    for provider_id, table in providers.items():
        if block:
            block.append("")
        block.append(f"[{PROVIDER_TABLE}.{toml_key(provider_id)}]")
        block.extend(toml_assignment(key, value) for key, value in table.items())
        block.append("")
    return block or [CODEX_NO_HOST_NOTE]


def check_marker_placement(lines: list[str], index: int, has_tables: bool) -> None:
    """Reject a marker position that would move the injected keys."""

    def significant(text: str) -> bool:
        return bool(text) and not text.startswith("#")

    for line in lines[:index]:
        if line.lstrip().startswith("["):
            raise ConfigError(
                f"`{CODEX_MARKER}` sits after a table header; move it above the"
                " first one, where the top-level keys live"
            )
    if not has_tables:
        return
    for line in lines[index + 1 :]:
        stripped = line.strip()
        if not significant(stripped):
            continue
        if not stripped.startswith("["):
            raise ConfigError(
                f"the injected {PROVIDER_TABLE} table would swallow `{stripped}`;"
                f" move `{CODEX_MARKER}` above a table header"
            )
        return


def collapse_blank_lines(lines: list[str]) -> list[str]:
    out: list[str] = []
    for line in lines:
        if line == "" and out and out[-1] == "":
            continue
        out.append(line)
    return out


def codex_developer_value(text: str) -> str:
    """The general `developer_instructions` string, or "" when absent."""
    try:
        document = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"the general source does not parse ({exc})") from None
    value = document.get(CODEX_DEVELOPER_KEY, "")
    if not isinstance(value, str):
        raise ConfigError(f"`{CODEX_DEVELOPER_KEY}` must be a string")
    return value


def apply_custom_prompt(
    lines: list[str], general_value: str, custom_text: str, insert_at: int
) -> list[str]:
    """Rewrite `developer_instructions` with the overlay text appended.

    The assignment is replaced with one TOML-encoded basic string, so an
    overlay with quotes, backslashes, or newlines stays valid TOML. The general
    source must keep that key on one basic-string line for that rewrite to be
    possible.
    """
    combined = f"{general_value}\n\n{custom_text}" if general_value else custom_text
    assignment = toml_assignment(CODEX_DEVELOPER_KEY, combined.rstrip())
    matches = [
        index
        for index, line in enumerate(lines)
        if DEVELOPER_ASSIGNMENT.match(line)
    ]
    if not matches:
        return lines[:insert_at] + [assignment] + lines[insert_at:]
    if len(matches) > 1:
        raise ConfigError(
            f"general source carries more than one `{CODEX_DEVELOPER_KEY}`"
            " assignment"
        )
    index = matches[0]
    expected = toml_assignment(CODEX_DEVELOPER_KEY, general_value)
    if lines[index] != expected:
        raise ConfigError(
            f"keep `{CODEX_DEVELOPER_KEY}` on one basic-string line in the"
            " general source; the custom overlay rewrites that assignment"
        )
    lines[index] = assignment
    return lines


def compose_codex(
    text: str,
    host: dict[str, Any] | None,
    host_name: str | None,
    custom_text: str = "",
) -> str:
    lines = text.split("\n")
    markers = [
        index for index, line in enumerate(lines) if line.strip() == CODEX_MARKER
    ]
    if len(markers) != 1:
        raise ConfigError(
            f"general source needs exactly one `{CODEX_MARKER}` line,"
            f" found {len(markers)}"
        )
    section = host_section("codex", host)
    check_marker_placement(lines, markers[0], bool(section.get(PROVIDER_TABLE)))
    insert_at = markers[0]
    lines[markers[0] : markers[0] + 1] = codex_host_block(section)
    if custom_text:
        general_value = codex_developer_value(text)
        lines = apply_custom_prompt(lines, general_value, custom_text, insert_at)
    body = "\n".join(collapse_blank_lines(lines))
    return f"{marker_line('codex', host_name)}\n{body}"


def validate(tool: str, source: Path, text: str) -> None:
    try:
        if tool == "codex":
            tomllib.loads(text)
        elif tool == "opencode":
            parse_jsonc(text)
        else:
            json.loads(text)
    except ValueError as exc:
        raise ConfigError(
            f"{source}: the composed config does not parse; any position in the"
            f" message is in the composed file, not in this source ({exc})"
        ) from None


def render(
    tool: str,
    repo: Path,
    host_name: str | None,
    host: dict[str, Any] | None,
    custom_text: str = "",
) -> Rendered:
    source = repo / SOURCE_FILES[tool]
    try:
        section = host_section(tool, host)
        if tool == "codex":
            text = compose_codex(read_text(source), host, host_name, custom_text)
        else:
            general = load_jsonc(source)
            if not isinstance(general, dict):
                raise ConfigError(f"{source}: top level must be a JSON object")
            compose = compose_opencode if tool == "opencode" else compose_claude
            text = compose(general, section, host_name)
        validate(tool, source, text)
    except ConfigError as exc:
        raise ConfigError(f"{tool}: {exc}") from None
    return Rendered(tool, text, Path(TARGET_FILES[tool]).expanduser())


def render_all(
    tools: list[str],
    repo: Path,
    host_name: str | None,
    host: dict[str, Any] | None,
    custom_text: str = "",
) -> list[Rendered]:
    """Compose and validate every target before the first one is touched."""
    return [render(tool, repo, host_name, host, custom_text) for tool in tools]


def resolve_custom_dir(repo: Path, explicit: str | None) -> Path:
    """The custom overlay folder: --custom-dir, then the environment, then
    the sibling of the repository. Absolute with `..` collapsed."""
    if explicit:
        raw = explicit
    elif os.environ.get(CUSTOM_DIR_ENV):
        raw = os.environ[CUSTOM_DIR_ENV]
    else:
        raw = str(repo.parent / CUSTOM_DIR_NAME)
    return Path(os.path.abspath(os.path.expanduser(raw)))


def custom_prompt(custom_dir: Path) -> str:
    """The overlay prompt text, trimmed; empty when the folder has none."""
    path = custom_dir / CUSTOM_PROMPT_NAME
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return ""
    except UnicodeDecodeError as exc:
        raise ConfigError(f"{path}: not valid UTF-8 ({exc.reason})") from None
    except OSError as exc:
        raise ConfigError(f"{path}: {exc.strerror}") from None
    return text.strip()


def load_host(repo: Path, host_name: str | None) -> dict[str, Any] | None:
    if host_name is None:
        return None
    path = repo / HOSTS_DIR / f"{host_name}.jsonc"
    if not path.exists():
        raise ConfigError(f"host: {path}: no such host profile")
    try:
        profile = load_jsonc(path)
    except ConfigError as exc:
        raise ConfigError(f"host: {exc}") from None
    if not isinstance(profile, dict):
        raise ConfigError(f"host: {path}: profile must be a JSON object")
    validate_host(profile)
    return expand_object(profile, "", path)


def read_target(path: Path) -> str:
    if not path.exists():
        return ""
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"{path}: {exc.strerror}") from None


def select_tools(names: list[str]) -> list[str]:
    if not names:
        return list(TOOLS)
    unknown = [name for name in names if name not in TOOLS]
    if unknown:
        raise ConfigError(
            f"{unknown[0]}: unknown tool (choose from {', '.join(TOOLS)})"
        )
    return names


def mask_line(line: str) -> str:
    """Hide the value of a credential-named key in one diff line."""
    for pattern in SECRET_ASSIGNMENTS:
        line = pattern.sub(mask_assignment, line)
    return line


def mask_assignment(match: re.Match[str]) -> str:
    key_is_secret = SECRET_KEY.search(match.group("key"))
    value_is_secret = SECRET_VALUE.match(match.group("value"))
    if key_is_secret or value_is_secret:
        return f'{match.group("head")}{MASKED_VALUE}'
    return match.group(0)


def print_diff(current: str, item: Rendered) -> None:
    for line in difflib.unified_diff(
        current.splitlines(),
        item.text.splitlines(),
        fromfile=f"installed {item.target}",
        tofile=f"composed {item.tool}",
        lineterm="",
    ):
        print(mask_line(line))


def scope_label(tools: list[str]) -> str:
    """Name the tools a summary covers: setup.sh renders one tool per process."""
    return f"({', '.join(tools)})"


def rerun_hint(host_name: str | None, rendered: list[Rendered]) -> str:
    """A command that updates the targets without dropping the installed host."""
    command = f"bash {SETUP_LABEL} render"
    host = host_name
    if host is None:
        for item in rendered:
            host = installed_host(item.tool, read_target(item.target))
            if host is not None:
                break
    return command if host is None else f"{command} --host {host}"


def scan(rendered: list[Rendered]) -> int:
    """Print ok or drift with a masked diff per target; return the drift count."""
    drifted = 0
    for item in rendered:
        current = read_target(item.target)
        if current == item.text:
            print(f"ok       {item.tool:<9} {item.target}")
            continue
        drifted += 1
        print(f"drift    {item.tool:<9} {item.target}")
        print_diff(current, item)
    return drifted


def verify_tail(output: str) -> str:
    lines = output.splitlines()[:VERIFY_OUTPUT_LINES]
    if not lines:
        return "  (no output)"
    return "\n".join(f"  {line}" for line in lines)


def verify_problems(
    returncode: int, stdout: str, stderr: str, config_path: Path
) -> str:
    """Say how the binary rejected the composed config, or "" when it loaded it."""
    command = " ".join((VERIFY_TOOL, *VERIFY_COMMAND))
    if returncode != 0:
        return f"`{command}` exited {returncode}\n{verify_tail(f'{stdout}{stderr}')}"
    names = {str(config_path), os.path.realpath(config_path)}
    if not any(name in stdout for name in names):
        return f"`{command}` did not load {config_path}\n{verify_tail(stdout)}"
    diagnostics = [
        line
        for line in stderr.splitlines()
        if VERIFY_DIAGNOSTIC in line
        and VERIFY_REJECTION in line
        and str(config_path) in line
    ]
    if not diagnostics:
        return ""
    tail = verify_tail("\n".join(diagnostics))
    return f"`{command}` rejected part of the composed config\n{tail}"


def verify_environment(config_dir: Path) -> dict[str, str]:
    """An environment in which the binary writes only under `config_dir`."""
    environment = {**os.environ, VERIFY_CONFIG_ENV: str(config_dir)}
    for name, subdir in VERIFY_XDG_DIRS:
        directory = config_dir / subdir
        directory.mkdir(parents=True, exist_ok=True)
        environment[name] = str(directory)
    return environment


def kill_group(process: subprocess.Popen[str]) -> None:
    """Kill the process and whatever it spawned, then reap it."""
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except OSError:
        process.kill()
    process.communicate()


def run_verify(command: list[str], config_dir: Path) -> tuple[int, str, str]:
    """Run the binary inside `config_dir`; on a timeout, take the group with it."""
    try:
        environment = verify_environment(config_dir)
        process = subprocess.Popen(
            command,
            cwd=config_dir,
            env=environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
    except OSError as exc:
        raise ConfigError(
            f"{VERIFY_TOOL}: cannot run `{' '.join(command)}`: {exc}"
        ) from None
    try:
        stdout, stderr = process.communicate(timeout=VERIFY_TIMEOUT)
    except subprocess.TimeoutExpired:
        kill_group(process)
        raise ConfigError(
            f"{VERIFY_TOOL}: `{' '.join(command)}` did not finish within"
            f" {VERIFY_TIMEOUT}s"
        ) from None
    return process.returncode, stdout, stderr


def verify_opencode(item: Rendered) -> bool:
    """Load the composed config with the real binary; return False if skipped."""
    binary = shutil.which(VERIFY_TOOL)
    if binary is None:
        print(
            f"render-configs: {VERIFY_TOOL} is not on PATH;"
            " the composed config was not verified",
            file=sys.stderr,
        )
        return False
    config_dir = Path(tempfile.mkdtemp(prefix=TEMP_PREFIX))
    try:
        config_path = config_dir / VERIFY_CONFIG_NAME
        try:
            config_path.write_text(item.text, encoding="utf-8")
        except OSError as exc:
            raise ConfigError(f"{VERIFY_TOOL}: {config_path}: {exc.strerror}") from None
        command = [binary, *VERIFY_COMMAND]
        returncode, stdout, stderr = run_verify(command, config_dir)
        problems = verify_problems(returncode, stdout, stderr, config_path)
    finally:
        shutil.rmtree(config_dir, ignore_errors=True)
    if problems:
        raise ConfigError(f"{VERIFY_TOOL}: {problems}")
    return True


def backup_path(target: Path) -> Path:
    """The first free <target>.bak, <target>.bak.1, ... — never overwrite one."""
    candidate = Path(f"{target}{BACKUP_SUFFIX}")
    number = 0
    while candidate.exists() or candidate.is_symlink():
        number += 1
        candidate = Path(f"{target}{BACKUP_SUFFIX}.{number}")
    return candidate


def back_up_foreign(item: Rendered) -> Path | None:
    """Move a foreign regular file aside just before it is replaced.

    A symlink is left to `os.replace`: its target stays untouched. A file this
    script generated gets no backup, so a second install keeps the first one.
    An earlier backup is never reused: the next one is numbered.
    """
    target = item.target
    if target.is_symlink() or not target.is_file():
        return None
    try:
        current = target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        current = ""
    if is_generated(item.tool, current):
        return None
    backup = backup_path(target)
    try:
        os.replace(target, backup)
    except OSError as exc:
        raise ConfigError(f"{item.tool}: {target}: {exc.strerror}") from None
    return backup


def cmd_pull(host: dict[str, Any] | None) -> int:
    for entry in (host or {}).get("pull") or []:
        print(entry)
    return EXIT_OK


def cmd_check(
    repo: Path,
    host_name: str | None,
    host: dict[str, Any] | None,
    tools: list[str],
    custom_text: str = "",
) -> int:
    rendered = render_all(tools, repo, host_name, host, custom_text)
    drifted = scan(rendered)
    scope = scope_label(tools)
    if drifted:
        hint = rerun_hint(host_name, rendered)
        print(f"\n{drifted} target(s) drifted {scope}. Run {hint} to update.")
        return EXIT_DRIFT
    print(f"\nAll targets up to date {scope}.")
    return EXIT_OK


def cmd_dry_run(
    repo: Path,
    host_name: str | None,
    host: dict[str, Any] | None,
    tools: list[str],
    custom_text: str = "",
) -> int:
    rendered = render_all(tools, repo, host_name, host, custom_text)
    drifted = scan(rendered)
    scope = scope_label(tools)
    if not drifted:
        print(f"\nAll targets up to date {scope} — dry run, nothing written.")
        return EXIT_OK
    print(f"\n{drifted} target(s) would change {scope} — dry run, nothing written.")
    print(f"Run {rerun_hint(host_name, rendered)} to update.")
    return EXIT_OK


def cmd_verify(rendered: list[Rendered]) -> int:
    for item in rendered:
        if item.tool != VERIFY_TOOL:
            continue
        state = "verified" if verify_opencode(item) else "unverified"
        print(f"{state:<10} {item.tool:<9} {item.target} (nothing written)")
        return EXIT_OK
    raise ConfigError(f"--verify needs the {VERIFY_TOOL} target; name it in TOOL")


def cmd_install(
    rendered: list[Rendered],
    backup_foreign: bool,
    verify: bool,
    guard_downgrade: bool,
) -> int:
    # A hostless render must not silently replace what a host profile generated.
    if guard_downgrade:
        for item in rendered:
            refuse_downgrade(item, read_target(item.target))
    # Verification, then backup, then replace: nothing outside this order.
    if verify:
        for item in rendered:
            if item.tool == VERIFY_TOOL:
                verify_opencode(item)
    for item in rendered:
        if read_target(item.target) == item.text and not item.target.is_symlink():
            print(f"ok       {item.tool:<9} {item.target}")
            continue
        if backup_foreign:
            backup = back_up_foreign(item)
            if backup is not None:
                print(f"backup   {item.tool:<9} {item.target} -> {backup}")
        try:
            write_atomic(item.target, item.text, TARGET_MODES[item.tool])
        except OSError as exc:
            raise ConfigError(f"{item.tool}: {item.target}: {exc.strerror}") from None
        print(f"wrote    {item.tool:<9} {item.target}")
    scope = scope_label([item.tool for item in rendered])
    print(f"\n{len(rendered)} target(s) checked {scope}.")
    return EXIT_OK


def cmd_print_target(tool: str) -> int:
    select_tools([tool])
    print(Path(TARGET_FILES[tool]).expanduser())
    return EXIT_OK


def cmd_print_marker(tool: str) -> int:
    select_tools([tool])
    print(MARKER_PREFIXES[tool])
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    summary = (__doc__ or "").strip().split("\n", 1)[0]
    parser = argparse.ArgumentParser(description=summary)
    parser.add_argument("--host", metavar="NAME",
                        help="host profile at hosts/NAME.jsonc (default: none)")
    parser.add_argument("--repo", metavar="DIR",
                        help="repository root (default: the script's parent)")
    parser.add_argument("--custom-dir", metavar="DIR",
                        help="custom overlay folder for the Codex prompt"
                             " (default: $CUSTOM_LLM_DIR, else the repository's"
                             " sibling custom_llm)")
    parser.add_argument("--check", action="store_true",
                        help="print a diff per drifted target, write nothing")
    parser.add_argument("--dry-run", action="store_true",
                        help="print the same diff as --check, write nothing")
    parser.add_argument("--verify", action="store_true",
                        help="load the composed opencode config with the opencode"
                             " binary before installing; alone, install nothing")
    parser.add_argument("--backup-if-foreign", action="store_true",
                        help="rename a foreign target to <target>.bak[.N] before"
                             " replacing it")
    parser.add_argument("--pull", action="store_true",
                        help="print the host profile's pull entries")
    parser.add_argument("--print-target", metavar="TOOL",
                        help="print TOOL's target path and exit")
    parser.add_argument("--print-marker", metavar="TOOL",
                        help="print the marker that identifies a generated"
                             " TOOL target and exit")
    parser.add_argument("tools", nargs="*", metavar="TOOL",
                        help="opencode, claude, or codex (default: all)")
    return parser


def main(argv: list[str]) -> int:
    args = build_parser().parse_args(argv)
    default_repo = Path(__file__).resolve().parent.parent
    repo = Path(args.repo).resolve() if args.repo else default_repo
    host_name = None if args.host in (None, GENERAL_ONLY) else args.host
    try:
        if args.print_target is not None:
            return cmd_print_target(args.print_target)
        if args.print_marker is not None:
            return cmd_print_marker(args.print_marker)
        host = load_host(repo, host_name)
        if args.pull:
            return cmd_pull(host)
        tools = select_tools(args.tools)
        # Only the Codex target consumes the overlay text; a broken AGENTS.md
        # must not block a render of the other tools.
        custom_text = ""
        if "codex" in tools:
            custom_text = custom_prompt(
                resolve_custom_dir(repo, args.custom_dir)
            )
        if args.check:
            return cmd_check(repo, host_name, host, tools, custom_text)
        if args.dry_run:
            return cmd_dry_run(repo, host_name, host, tools, custom_text)
        rendered = render_all(tools, repo, host_name, host, custom_text)
        # Without --backup-if-foreign, `--verify` is a report: compose, verify,
        # install nothing. With it, verify is the install path's first step.
        if args.verify and not args.backup_if_foreign:
            return cmd_verify(rendered)
        # An explicit `--host none` is a deliberate downgrade; a missing --host
        # is not, so only the latter is guarded.
        guard = host_name is None and args.host != GENERAL_ONLY
        return cmd_install(rendered, args.backup_if_foreign, args.verify, guard)
    except ConfigError as exc:
        print(f"render-configs: {exc}", file=sys.stderr)
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
