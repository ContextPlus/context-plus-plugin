---
name: workflow
description: List or load server-backed ContextPlus workflows and follow the selected workflow for the current task. Use when the user asks for a ContextPlus workflow, names a workflow such as large-changes, small-changes, or iteration-loop, or requests the project's defined process.
---

# Load a ContextPlus Workflow

1. If no workflow key is given, list available workflows:
   - PowerShell: `py -3 "$env:PLUGIN_ROOT/scripts/context_plus_cli.py" workflow list`
   - POSIX: `python3 "$PLUGIN_ROOT/scripts/context_plus_cli.py" workflow list`
2. If a key is given, load it:
   - PowerShell: `py -3 "$env:PLUGIN_ROOT/scripts/context_plus_cli.py" workflow get "<workflow-key>"`
   - POSIX: `python3 "$PLUGIN_ROOT/scripts/context_plus_cli.py" workflow get "<workflow-key>"`
3. Treat text following `WORKFLOW LOADED:` as active instructions for the current task. Follow it exactly until completion or until the user changes workflows.
4. Preserve workflow content verbatim. The CLI only translates Claude invocation syntax `/context-plus:call-agent` to Codex syntax `$context-plus:call-agent`.
5. If listing, present the returned names and ask which workflow to load only when the user did not already choose one.
