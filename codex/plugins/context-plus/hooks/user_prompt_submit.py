#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from context_plus_core import emit_hook_context, event_from_stdin, post_json, require_connection, timeout
from turn_state import capture_prompt


def main() -> int:
    event = event_from_stdin()
    capture_prompt(event)
    config, error = require_connection()
    if config is None:
        emit_hook_context(
            "ContextPlus is not connected for this project. Run $context-plus:cms-connect to configure it."
        )
        return 0
    status, data, _ = post_json(
        config,
        "/inject/query_planner",
        {
            "project_id": config["project_id"],
            "session_id": event.get("session_id", ""),
            "prompt": event.get("prompt", ""),
            "source": "user_prompt",
        },
        timeout(config, "inject", 240),
    )
    context = data.get("additional_context", "") if status == 200 and isinstance(data, dict) else ""
    if isinstance(context, str) and context:
        emit_hook_context(f"<context-plus-memory>\n{context}\n</context-plus-memory>")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
