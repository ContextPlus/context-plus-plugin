#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from context_plus_core import event_from_stdin, post_json, require_connection, timeout
from turn_state import clear_session


def main() -> int:
    event = event_from_stdin()
    clear_session(event)
    config, _ = require_connection()
    if config is None:
        print("ContextPlus is installed but not connected. Run $context-plus:cms-connect for this project.")
        return 0
    post_json(
        config,
        "/inject/reset_session",
        {"project_id": config["project_id"], "session_id": event.get("session_id", "")},
        timeout(config, "reset_session", 10),
    )
    print(json.dumps({}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
