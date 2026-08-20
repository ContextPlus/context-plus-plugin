#!/usr/bin/env python3
"""Shared stdlib client and configuration helpers for ContextPlus on Codex."""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, OSError):
    pass

NESTED_CONFIG_KEYS = ("timeouts", "post_turn_triage")
SENSITIVE_KEYS = re.compile(
    r"(?:api[_-]?key|authorization|credential|password|passwd|secret|token|private[_-]?key|access[_-]?key)",
    re.IGNORECASE,
)
SECRET_PATTERNS = (
    re.compile(r"cms_live_[A-Za-z0-9_-]+"),
    re.compile(r"sk-(?:proj-)?[A-Za-z0-9_-]{16,}"),
    re.compile(r"(?:gh[opsu]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"Bearer\s+[A-Za-z0-9._~+/-]+=*", re.IGNORECASE),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"),
)


def plugin_root() -> Path:
    value = os.environ.get("PLUGIN_ROOT") or os.environ.get("CLAUDE_PLUGIN_ROOT")
    return Path(value).resolve() if value else Path(__file__).resolve().parent.parent


def project_root(start: str | Path | None = None) -> Path:
    # An env var wins ONLY if a project config is actually there. Under a git WORKTREE
    # it names the worktree while the config lives at the main checkout's root, so
    # honouring it unconditionally dead-ends every lookup below it.
    for key in ("CODEX_PROJECT_DIR", "CLAUDE_PROJECT_DIR"):
        value = os.environ.get(key)
        if value:
            root = Path(value).resolve()
            if any(c.is_file() for c in project_config_candidates(root)):
                return root
    current = Path(start or os.getcwd()).resolve()
    if current.is_file():
        current = current.parent
    # A CONFIG-bearing ancestor beats a merely .git-bearing one: a git worktree has a
    # .git FILE of its own, so the marker alone would stop at the worktree and miss the
    # config at the main checkout's root.
    for candidate in (current, *current.parents):
        if any(c.is_file() for c in project_config_candidates(candidate)):
            return candidate
    for candidate in (current, *current.parents):
        if (candidate / ".git").exists():
            return candidate
    return current


def project_config_candidates(root: Path | None = None) -> tuple[Path, Path]:
    root = root or project_root()
    return (
        root / ".context-plus" / "cms.config.json",
        root / ".claude" / "cms.config.json",
    )


def active_project_config(root: Path | None = None) -> Path:
    candidates = project_config_candidates(root)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return candidates[0]


def _read_object(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    try:
        with path.open(encoding="utf-8-sig") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        return None, f"config not found at {path}"
    except (OSError, json.JSONDecodeError) as exc:
        return None, f"config unreadable at {path}: {exc}"
    if not isinstance(data, dict):
        return None, f"config at {path} is not a JSON object"
    return data, None


def load_config(root: Path | None = None) -> tuple[dict[str, Any] | None, str | None]:
    try:
        plugin_data, plugin_error = _read_object(plugin_root() / "config" / "cms.plugin.json")
        project_path = active_project_config(root)
        project_data, project_error = _read_object(project_path)
        merged: dict[str, Any] = dict(plugin_data or {})
        for key, value in (project_data or {}).items():
            if key in NESTED_CONFIG_KEYS and isinstance(merged.get(key), dict) and isinstance(value, dict):
                merged[key] = {**merged[key], **value}
            else:
                merged[key] = value
        if merged:
            return merged, None
        return None, "; ".join(filter(None, (plugin_error, project_error))) or "merged config is empty"
    except Exception as exc:
        return None, f"config assembly failed: {exc}"


def require_connection(root: Path | None = None) -> tuple[dict[str, Any] | None, str | None]:
    config, error = load_config(root)
    if config is None:
        return None, error
    missing = [key for key in ("mcp_base_url", "project_id", "api_key") if not config.get(key)]
    if missing:
        return None, f"missing required config values: {', '.join(missing)}"
    return config, None


def timeout(config: dict[str, Any], name: str, fallback: float) -> float:
    values = config.get("timeouts")
    try:
        return float(values.get(name, fallback)) if isinstance(values, dict) else fallback
    except (TypeError, ValueError):
        return fallback


def auth_headers(config: dict[str, Any]) -> dict[str, str]:
    project_id = str(config["project_id"])
    return {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {config['api_key']}",
        "X-CMS-Project-Id": project_id,
    }


def post_json(
    config: dict[str, Any],
    route: str,
    payload: dict[str, Any],
    timeout_seconds: float,
) -> tuple[int | None, Any, str | None]:
    url = str(config["mcp_base_url"]).rstrip("/") + route
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=auth_headers(config),
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            raw = response.read()
            data = json.loads(raw) if raw else {}
            return response.getcode(), data, None
    except urllib.error.HTTPError as exc:
        try:
            raw = exc.read()
            data = json.loads(raw) if raw else {}
        except Exception:
            data = {}
        return exc.code, data, str(exc.reason)
    except Exception as exc:
        return None, None, f"{type(exc).__name__}: {exc}"


def write_connection(project_id: str, api_key: str, root: Path | None = None) -> Path:
    destination = (root or project_root()) / ".context-plus" / "cms.config.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps({"project_id": project_id, "api_key": api_key}, indent=2) + "\n"
    descriptor, temporary_name = tempfile.mkstemp(prefix="cms.config.", suffix=".tmp", dir=destination.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(payload)
        try:
            os.chmod(temporary, 0o600)
        except OSError:
            pass
        os.replace(temporary, destination)
        verified, error = _read_object(destination)
        if error or not verified or not verified.get("project_id") or not verified.get("api_key"):
            destination.unlink(missing_ok=True)
            raise OSError("wrote config but verification failed")
        return destination
    finally:
        temporary.unlink(missing_ok=True)


def redact_text(value: str, limit: int | None = None) -> str:
    redacted = value
    for pattern in SECRET_PATTERNS:
        redacted = pattern.sub("[REDACTED]", redacted)
    if limit is not None and len(redacted) > limit:
        return redacted[:limit] + "..."
    return redacted


def redact(value: Any, limit: int = 2000) -> Any:
    if isinstance(value, dict):
        return {
            str(key): "[REDACTED]" if SENSITIVE_KEYS.search(str(key)) else redact(item, limit)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact(item, limit) for item in value[:50]]
    if isinstance(value, str):
        return redact_text(value, limit)
    return value


def summary(value: Any, limit: int = 500) -> str:
    try:
        rendered = value if isinstance(value, str) else json.dumps(redact(value), ensure_ascii=False, sort_keys=True)
    except Exception:
        rendered = repr(value)
    return redact_text(str(rendered).replace("\x00", ""), limit)


def event_from_stdin() -> dict[str, Any]:
    try:
        data = json.load(os.sys.stdin)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def emit_hook_context(context: str) -> None:
    if not context:
        return
    output = {
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": context,
        }
    }
    print(json.dumps(output, ensure_ascii=False))


def installed_version() -> str | None:
    data, _ = _read_object(plugin_root() / ".codex-plugin" / "plugin.json")
    return str(data.get("version")) if data and data.get("version") else None


def translate_workflow(content: str) -> str:
    return content.replace("/context-plus:call-agent", "$context-plus:call-agent")


def model_override(preference: Any) -> str | None:
    value = str(preference or "").strip().lower()
    if not value or value in {"inherit", "default", "none", "null"}:
        return None
    aliases = {
        "opus": "gpt-5.6-sol",
        "sonnet": "gpt-5.6-terra",
        "haiku": "gpt-5.6-luna",
    }
    return aliases.get(value, value)
