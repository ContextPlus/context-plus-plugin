---
name: request-context
description: Retrieve additional ContextPlus memory for a running dynamic agent using its launcher-issued agent session UUID and a precise need statement. Use only during a ContextPlus dynamic-agent task when more project history or policy context is required.
---

# Request Mid-task Context

1. Require the launcher-provided `agent_session_id` and a non-empty precise request.
2. Run:
   - PowerShell: `py -3 "$env:PLUGIN_ROOT/scripts/context_plus_cli.py" request-context "<agent-session-id>" "<precise-request>"`
   - POSIX: `python3 "$PLUGIN_ROOT/scripts/context_plus_cli.py" request-context "<agent-session-id>" "<precise-request>"`
3. Use the returned context verbatim to continue the current task.
4. Treat an empty response as valid: no additional relevant memory was found.
5. Never mint a UUID, reuse an ID from another invocation, summarize the response, or call the endpoint through an MCP service principal.
