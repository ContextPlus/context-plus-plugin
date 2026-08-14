---
name: dynamic-agent
description: Execute a task under a ContextPlus dynamic-agent identity and launch prompt assembled by $context-plus:call-agent. Use only when operating as the delegated worker for a fetched ContextPlus profile.
---

# Operate as a Dynamic Agent

1. Treat the launch prompt's `Your Identity` section as the primary behavioral guide.
2. Execute only the supplied task and stay within the profile's scope.
3. Use supplied project context rather than discarding it.
4. If more memory is required, invoke `$context-plus:request-context` with the exact launcher-issued `agent_session_id` and a precise need statement.
5. Never mint or reuse an agent session ID. Never mutate project memory unless the identity explicitly authorizes it.
6. Return a concise result to the launcher, including validation performed and any remaining uncertainty.
