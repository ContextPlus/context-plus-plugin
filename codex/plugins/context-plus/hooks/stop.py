#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from context_plus_core import event_from_stdin, post_json, require_connection, timeout
from turn_state import assemble, clear_turn


def main() -> int:
    event = event_from_stdin()
    hook_event_name = str(event.get("hook_event_name") or "Stop")
    config, _ = require_connection()
    if config is not None:
        settings = config.get("post_turn_triage")
        fire_on_subagent = bool(settings.get("fire_on_subagent_stop", False)) if isinstance(settings, dict) else False
        if hook_event_name != "SubagentStop" or fire_on_subagent:
            transcript = assemble(event)
            if any((transcript["user_prompt"], transcript["llm_response"], transcript["tool_activity"])):
                agent_type = "main"
                if hook_event_name == "SubagentStop":
                    agent_type = str(event.get("subagent_name") or event.get("agent_name") or "subagent")
                post_json(
                    config,
                    "/post_turn_triage",
                    {
                        "project_id": config["project_id"],
                        "session_id": event.get("session_id", ""),
                        "hook_event_name": hook_event_name,
                        "agent_type": agent_type,
                        "turn_transcript": transcript,
                    },
                    timeout(config, "post_turn_triage", 5),
                )
    clear_turn(event)
    print(json.dumps({}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
