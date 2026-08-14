# ContextPlus for Codex

This directory is a Codex-native package alongside the existing Claude Code plugin. The Claude package under `plugins/context-plus` remains unchanged.

## What is converted

- `UserPromptSubmit` memory injection through `/inject/query_planner`
- Event-native post-turn triage through `/post_turn_triage`
- `SessionStart` session reset through `/inject/reset_session`
- Server-backed workflow listing/loading
- Server-backed dynamic-agent listing and launch specifications
- Mid-task agent memory retrieval
- Project connection and status diagnostics

Codex hooks capture prompts, tool results, and final assistant messages from hook event fields. They do not parse Codex transcript files.

## Install from GitHub

```powershell
codex plugin marketplace add ContextPlus/context-plus-plugin
codex plugin add context-plus@context-plus
```

Trust the plugin hooks when Codex prompts. Start a new Codex session after installation.

## Configuration

The Codex package prefers `<project>/.context-plus/cms.config.json` and falls back to the existing `<project>/.claude/cms.config.json`. This makes an already-connected Claude project work without copying credentials.

To create a Codex-specific connection, invoke `$context-plus:cms-connect <project-id> <api-key>`. Add `.context-plus/cms.config.json` to the project's ignore rules because it contains a secret.

## Skills

- `$context-plus:cms-connect`
- `$context-plus:status`
- `$context-plus:workflow`
- `$context-plus:call-agent`
- `$context-plus:request-context`
- `$context-plus:dynamic-agent`

`$context-plus:call-agent` fetches each profile at invocation time and delegates using a generic Codex subagent. It does not duplicate project agents into stale local files.

## Compatibility notes

- Workflow content translates `/context-plus:call-agent` to `$context-plus:call-agent` when loaded.
- Claude model preferences map as `opus -> gpt-5.6-sol`, `sonnet -> gpt-5.6-terra`, and `haiku -> gpt-5.6-luna`; `inherit` leaves the Codex model unchanged.
- Tool activity is recursively redacted before triage. Known PAT, bearer, private-key, GitHub, OpenAI, AWS, and ContextPlus secret forms are removed.
- Subagent-stop triage remains disabled by default and follows `post_turn_triage.fire_on_subagent_stop`.