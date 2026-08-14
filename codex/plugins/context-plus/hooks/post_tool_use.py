#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from context_plus_core import event_from_stdin
from turn_state import capture_tool


def main() -> int:
    capture_tool(event_from_stdin())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
