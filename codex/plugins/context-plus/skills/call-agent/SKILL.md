---
name: call-agent
description: List or invoke ContextPlus project-defined dynamic agents by fetching their current server profile and delegating a task to a Codex subagent. Use when a workflow requests $context-plus:call-agent, the user names a ContextPlus agent, or specialized project delegation is needed.
---

# Call a ContextPlus Dynamic Agent

1. If no agent ID is supplied, list available agents:
   - PowerShell: `py -3 "$env:PLUGIN_ROOT/scripts/context_plus_cli.py" agent list`
   - POSIX: `python3 "$PLUGIN_ROOT/scripts/context_plus_cli.py" agent list`
2. Require a concrete task when an agent ID is supplied.
3. Fetch a launch specification:
   - PowerShell: `py -3 "$env:PLUGIN_ROOT/scripts/context_plus_cli.py" agent launch-spec "<agent-id>" "<task>"`
   - POSIX: `python3 "$PLUGIN_ROOT/scripts/context_plus_cli.py" agent launch-spec "<agent-id>" "<task>"`
4. Parse the returned JSON. It contains a freshly minted `agent_session_id`, an optional Codex `model`, and the complete `prompt`.
5. Use Codex's subagent/delegation tool to launch one worker with the returned prompt. Use a short safe task name derived from `agent_name`. Pass the model override only when `model` is non-null and the delegation tool supports it.
6. Wait for the worker and return its result. Do not perform the delegated task yourself unless launching fails, in which case report the failure.
7. Never alter or summarize the profile instruction before launch. Never mint, reuse, or replace `agent_session_id`.
