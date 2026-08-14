#!/usr/bin/env python3
"""Persist and assemble Codex hook events without depending on transcript format."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any

from context_plus_core import redact, summary


def _safe_key(value: Any, fallback: str) -> str:
    text = str(value or fallback)
    digest = hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()[:20]
    return digest


def state_root() -> Path:
    configured = os.environ.get("PLUGIN_DATA") or os.environ.get("CLAUDE_PLUGIN_DATA")
    root = Path(configured) if configured else Path(tempfile.gettempdir()) / "context-plus-codex"
    path = root / "turn-state"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _session_dir(event: dict[str, Any]) -> Path:
    path = state_root() / _safe_key(event.get("session_id"), "unknown-session")
    path.mkdir(parents=True, exist_ok=True)
    return path


def _turn_dir(event: dict[str, Any], create: bool = True) -> Path | None:
    session = _session_dir(event)
    turn_id = event.get("turn_id")
    if turn_id:
        path = session / _safe_key(turn_id, "unknown-turn")
        if create:
            path.mkdir(parents=True, exist_ok=True)
            return path
        return path if path.is_dir() else None
    candidates = [item for item in session.iterdir() if item.is_dir()]
    if not candidates:
        if not create:
            return None
        path = session / _safe_key(str(time.time_ns()), "unknown-turn")
        path.mkdir(parents=True, exist_ok=True)
        return path
    return max(candidates, key=lambda item: item.stat().st_mtime_ns)


def _atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + f".{os.getpid()}.tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    os.replace(temporary, path)


def capture_prompt(event: dict[str, Any]) -> None:
    turn = _turn_dir(event)
    if turn is None:
        return
    record = {
        "session_id": str(event.get("session_id") or ""),
        "turn_id": str(event.get("turn_id") or ""),
        "prompt": summary(event.get("prompt") or "", 12000),
        "created_at": time.time(),
    }
    _atomic_json(turn / "prompt.json", record)


def _tool_phase(response: Any) -> str:
    if isinstance(response, dict):
        if response.get("isError") or response.get("is_error") or response.get("success") is False:
            return "failure"
    return "success"


def capture_tool(event: dict[str, Any]) -> None:
    turn = _turn_dir(event)
    if turn is None:
        return
    tool_name = str(event.get("tool_name") or "unknown")
    tool_input = redact(event.get("tool_input"))
    tool_response = redact(event.get("tool_response"))
    phase = _tool_phase(tool_response)
    record = {
        "tool_name": tool_name,
        "phase": phase,
        "input_summary": summary(tool_input),
        "output_summary" if phase == "success" else "error_summary": summary(tool_response),
        "created_at": time.time(),
    }
    use_id = event.get("tool_use_id") or f"{time.time_ns()}-{os.getpid()}"
    _atomic_json(turn / "tools" / f"{_safe_key(use_id, 'tool')}.json", record)


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def assemble(event: dict[str, Any]) -> dict[str, Any]:
    turn = _turn_dir(event, create=False)
    prompt_record = _read_json(turn / "prompt.json") if turn else None
    tools: list[dict[str, Any]] = []
    if turn and (turn / "tools").is_dir():
        records = []
        for path in (turn / "tools").glob("*.json"):
            record = _read_json(path)
            if record:
                records.append(record)
        records.sort(key=lambda item: float(item.get("created_at") or 0))
        tools = records[:100]

    tool_activity: list[dict[str, Any]] = []
    subagent_activity: list[dict[str, Any]] = []
    for record in tools:
        clean = {key: value for key, value in record.items() if key != "created_at"}
        normalized = str(record.get("tool_name") or "").lower()
        if normalized in {"agent", "spawn_agent", "collaboration.spawn_agent"} or normalized.endswith("__spawn_agent"):
            subagent_activity.append(
                {
                    "agent_name": "codex-subagent",
                    "phase": clean.get("phase", "success"),
                    "purpose": clean.get("input_summary", ""),
                    "output_summary" if clean.get("phase") == "success" else "error_summary": clean.get(
                        "output_summary" if clean.get("phase") == "success" else "error_summary", ""
                    ),
                }
            )
        else:
            tool_activity.append(clean)

    return {
        "user_prompt": (prompt_record or {}).get("prompt", ""),
        "llm_response": summary(event.get("last_assistant_message") or "", 20000),
        "tool_activity": tool_activity,
        "subagent_activity": subagent_activity,
    }


def clear_turn(event: dict[str, Any]) -> None:
    turn = _turn_dir(event, create=False)
    if turn and turn.is_dir():
        shutil.rmtree(turn, ignore_errors=True)


def clear_session(event: dict[str, Any]) -> None:
    session = _session_dir(event)
    shutil.rmtree(session, ignore_errors=True)
