#!/usr/bin/env python3
"""Command-line bridge used by ContextPlus Codex skills."""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path
from typing import Any

from context_plus_core import (
    installed_version,
    load_config,
    model_override,
    post_json,
    project_root,
    require_connection,
    timeout,
    translate_workflow,
    write_connection,
)


def fail(message: str) -> int:
    print(f"ContextPlus error: {message}")
    return 0


def error_detail(status: int | None, data: Any, transport: str | None) -> str:
    if transport and status is None:
        return transport
    if isinstance(data, dict):
        detail = data.get("detail")
        if isinstance(detail, dict):
            category = detail.get("error_category") or detail.get("error")
            message = detail.get("error_detail") or detail.get("message")
            if category or message:
                return ": ".join(str(item) for item in (category, message) if item)
        if isinstance(detail, str):
            return detail
        if data.get("error"):
            return str(data["error"])
    return f"unexpected HTTP status {status}"


def connected_config() -> tuple[dict[str, Any] | None, int]:
    config, error = require_connection()
    if config is None:
        return None, fail(f"not connected ({error}); run $context-plus:cms-connect")
    return config, 0


def api_call(route: str, extra: dict[str, Any] | None = None, timeout_name: str = "workflow") -> tuple[Any, int]:
    config, result = connected_config()
    if config is None:
        return None, result
    payload = {"project_id": config["project_id"], **(extra or {})}
    status, data, transport = post_json(config, route, payload, timeout(config, timeout_name, 30))
    if status != 200:
        return None, fail(error_detail(status, data, transport))
    return data, 0


def command_connect(args: argparse.Namespace) -> int:
    if not args.project_id or not args.api_key:
        return fail("missing arguments (need <project_id> <api_key>); no config was written")
    config, error = load_config(Path(args.project_dir).resolve() if args.project_dir else None)
    if config is None or not config.get("mcp_base_url"):
        return fail(f"could not load plugin config ({error}); no config was written")
    probe = {**config, "project_id": args.project_id, "api_key": args.api_key}
    status, data, transport = post_json(
        probe,
        "/workflows/list",
        {"project_id": args.project_id},
        timeout(probe, "workflow", 30),
    )
    if status != 200 or not isinstance(data, dict) or "workflows" not in data:
        return fail(f"connection rejected ({error_detail(status, data, transport)}); no config was written")
    destination = write_connection(args.project_id, args.api_key, Path(args.project_dir).resolve() if args.project_dir else None)
    print(f"Connected ContextPlus: wrote {destination}. Start a new Codex session to activate hooks.")
    return 0


def command_status(_: argparse.Namespace) -> int:
    config, error = require_connection()
    if config is None:
        print(f"[1/3] config: NOT CONNECTED - {error}.")
        print("[2/3] connection: skipped - fix config first.")
        print("[3/3] version: skipped - fix config first.")
        return 0
    print(f"[1/3] config: OK - project_id and api_key are present ({config['mcp_base_url']}).")
    status, data, transport = post_json(
        config,
        "/status",
        {"project_id": config["project_id"]},
        timeout(config, "workflow", 30),
    )
    if status == 200:
        print("[2/3] connection: OK - authenticated and project authorized.")
    else:
        print(f"[2/3] connection: FAIL - {error_detail(status, data, transport)}.")
    latest = data.get("latest_plugin_version") if status == 200 and isinstance(data, dict) else None
    current = installed_version()
    if not current or not latest or latest == "0.0.0":
        print("[3/3] version: version check unavailable.")
    elif current == latest:
        print(f"[3/3] version: up to date (v{current}).")
    else:
        print(f"[3/3] version: installed v{current}; service advertises v{latest}.")
    return 0


def command_workflow_list(_: argparse.Namespace) -> int:
    data, result = api_call("/workflows/list")
    if data is None:
        return result
    workflows = data.get("workflows", []) if isinstance(data, dict) else []
    if not workflows:
        print("No ContextPlus workflows are configured for this project.")
        return 0
    for workflow in workflows:
        if not isinstance(workflow, dict):
            continue
        key = workflow.get("workflow_key") or workflow.get("key") or workflow.get("name")
        description = workflow.get("description") or ""
        hint = workflow.get("trigger_hint") or ""
        suffix = f" | trigger: {hint}" if hint else ""
        print(f"{key}: {description}{suffix}")
    return 0


def command_workflow_get(args: argparse.Namespace) -> int:
    data, result = api_call("/workflows/get", {"workflow_key": args.workflow_key})
    if data is None:
        return result
    if not isinstance(data, dict):
        return fail("workflow response was not an object")
    name = data.get("name") or data.get("workflow_key") or args.workflow_key
    content = data.get("content")
    if not isinstance(content, str):
        return fail("workflow response did not contain text content")
    print(f"WORKFLOW LOADED: {name}\n")
    print("The following workflow is active for the current task. Follow it exactly.\n")
    print(translate_workflow(content))
    return 0


def command_agent_list(_: argparse.Namespace) -> int:
    data, result = api_call("/dynamic_agents/list", timeout_name="call_agent_tds")
    if data is None:
        return result
    agents = data.get("agents", []) if isinstance(data, dict) else []
    if not agents:
        print("No ContextPlus dynamic agents are configured for this project.")
        return 0
    for agent in agents:
        if not isinstance(agent, dict):
            continue
        identifier = agent.get("agent_id") or agent.get("name")
        description = agent.get("description") or agent.get("when_to_use") or ""
        print(f"{identifier}: {description}")
    return 0


def command_agent_spec(args: argparse.Namespace) -> int:
    data, result = api_call(
        "/dynamic_agents/get",
        {"agent_id": args.agent_id},
        timeout_name="call_agent_tds",
    )
    if data is None:
        return result
    if not isinstance(data, dict):
        return fail("dynamic-agent response was not an object")
    instruction = data.get("instruction") or data.get("role_instructions")
    if not isinstance(instruction, str) or not instruction.strip():
        return fail("dynamic-agent profile has no instruction text")
    session_id = str(uuid.uuid4())
    name = str(data.get("name") or data.get("agent_id") or args.agent_id)
    tool_preference = data.get("tool_preference")
    prompt_parts = [
        f"# Your Identity\n\nYou are the ContextPlus dynamic agent `{name}`.\n\n{instruction}",
        f"# Your Task\n\n{args.task}",
        "# Mid-task Context Retrieval\n\n"
        f"Your agent_session_id is `{session_id}`. If additional project memory is required, invoke "
        f"`$context-plus:request-context` with this ID verbatim and a precise need statement. Never mint or reuse an ID.",
    ]
    if tool_preference and str(tool_preference).strip().lower() not in {"none", "null", "inherit"}:
        prompt_parts.append(f"# Tool Guidance\n\n{tool_preference}")
    prompt_parts.append(
        "# Hard Rules\n\nFollow the identity instructions as your primary guide. Stay within scope, use project context, "
        "do not mutate project memory unless explicitly authorized, and return a concise result to the launcher."
    )
    launch_spec = {
        "agent_id": args.agent_id,
        "agent_name": name,
        "agent_session_id": session_id,
        "model": model_override(data.get("model_preference")),
        "prompt": "\n\n".join(prompt_parts),
    }
    print(json.dumps(launch_spec, ensure_ascii=False, indent=2))
    return 0


def command_request_context(args: argparse.Namespace) -> int:
    try:
        uuid.UUID(args.agent_session_id)
    except ValueError:
        return fail("agent_session_id is not a valid UUID")
    if not args.request.strip():
        return fail("request must be non-empty")
    data, result = api_call(
        "/inject/query_planner",
        {
            "session_id": args.agent_session_id,
            "prompt": args.request,
            "source": "agent_request",
        },
        timeout_name="request_context",
    )
    if data is None:
        return result
    context = data.get("additional_context", "") if isinstance(data, dict) else ""
    if isinstance(context, str):
        sys.stdout.write(context)
    return 0


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="ContextPlus Codex bridge")
    commands = root.add_subparsers(dest="command", required=True)

    connect = commands.add_parser("connect")
    connect.add_argument("project_id")
    connect.add_argument("api_key")
    connect.add_argument("--project-dir")
    connect.set_defaults(handler=command_connect)

    status = commands.add_parser("status")
    status.set_defaults(handler=command_status)

    workflow = commands.add_parser("workflow")
    workflow_commands = workflow.add_subparsers(dest="workflow_command", required=True)
    workflow_list = workflow_commands.add_parser("list")
    workflow_list.set_defaults(handler=command_workflow_list)
    workflow_get = workflow_commands.add_parser("get")
    workflow_get.add_argument("workflow_key")
    workflow_get.set_defaults(handler=command_workflow_get)

    agent = commands.add_parser("agent")
    agent_commands = agent.add_subparsers(dest="agent_command", required=True)
    agent_list = agent_commands.add_parser("list")
    agent_list.set_defaults(handler=command_agent_list)
    agent_spec = agent_commands.add_parser("launch-spec")
    agent_spec.add_argument("agent_id")
    agent_spec.add_argument("task")
    agent_spec.set_defaults(handler=command_agent_spec)

    request_context = commands.add_parser("request-context")
    request_context.add_argument("agent_session_id")
    request_context.add_argument("request")
    request_context.set_defaults(handler=command_request_context)
    return root


def main() -> int:
    args = parser().parse_args()
    return int(args.handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
