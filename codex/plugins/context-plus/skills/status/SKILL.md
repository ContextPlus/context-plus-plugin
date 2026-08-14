---
name: status
description: Diagnose the current project's ContextPlus configuration, live authentication, project authorization, and plugin version. Use for ContextPlus status, health, connection, authentication, or version troubleshooting.
---

# Check ContextPlus Status

Run the read-only plugin doctor from the project root:

- PowerShell: `py -3 "$env:PLUGIN_ROOT/scripts/context_plus_cli.py" status`
- POSIX: `python3 "$PLUGIN_ROOT/scripts/context_plus_cli.py" status`

Return all three labeled result lines. Do not modify configuration or retry with credentials supplied outside the project config.
