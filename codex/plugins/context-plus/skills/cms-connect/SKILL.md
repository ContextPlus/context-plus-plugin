---
name: cms-connect
description: Connect the current project to ContextPlus using a project ID and API key. Use when the user asks to configure, authenticate, reconnect, or initialize ContextPlus for a repository.
---

# Connect ContextPlus

1. Require a project ID and API key from the user. Never invent either value.
2. Run the plugin CLI from the project root:
   - PowerShell: `py -3 "$env:PLUGIN_ROOT/scripts/context_plus_cli.py" connect "<project-id>" "<api-key>"`
   - POSIX: `python3 "$PLUGIN_ROOT/scripts/context_plus_cli.py" connect "<project-id>" "<api-key>"`
3. Surface the single result line verbatim.
4. Never write config manually. The CLI validates `/workflows/list`, writes `.context-plus/cms.config.json` atomically only after a valid 200 response, and verifies the file.
5. Never echo or repeat the API key in the final response.
