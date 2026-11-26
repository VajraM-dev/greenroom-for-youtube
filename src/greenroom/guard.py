"""Write containment for the plugin's PreToolUse hook on Write|Edit. No heavy imports: it runs on every write."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path, PurePath, PureWindowsPath

GREENROOM_AGENTS = {"research-synth", "packager", "scripter", "researcher"}


def _norm(path: str) -> PurePath:
    return PurePath(os.path.normcase(path).casefold())  # case-insensitive compare (Windows, macOS APFS)


def write_decision(data: dict) -> str | None:
    """Return a deny reason, or None to leave the write to the normal permission flow."""
    # Only greenroom agents (which read untrusted text) are confined; the main session has Bash anyway,
    # so for it we block only .git/ writes (git hooks/config = code execution on the next CLI commit).
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()).resolve()
    agent = str(data.get("agent_type") or "")
    confined = agent.startswith("greenroom:") or agent in GREENROOM_AGENTS
    tool_input = data.get("tool_input") or {}
    target = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not isinstance(target, str) or not target:
        return "greenroom guard-write: no file_path in hook input" if confined else None
    if target.startswith(("\\\\", "//")) or PureWindowsPath(target).drive.startswith("\\\\"):
        return f"greenroom: refusing a network path: {target}"  # don't resolve it (SMB lookup)
    path = (root / target).resolve()
    try:
        parts = tuple(p.lower() for p in _norm(str(path)).relative_to(_norm(str(root))).parts)
    except ValueError:
        return f"greenroom agent {agent} may only write under .cache/: {target}" if confined else None
    if ".git" in parts:
        return f"greenroom: refusing a write inside .git/: {target}"
    if confined and parts[:1] != (".cache",):
        return f"greenroom agent {agent} may only write under .cache/: {target}"
    return None


def hook_output(raw: bytes) -> dict:
    """PreToolUse output for the hook JSON on stdin: {} (no opinion) or a deny decision."""
    try:
        reason = write_decision(json.loads(raw.decode("utf-8")))
    except (ValueError, AttributeError, TypeError) as exc:
        reason = f"greenroom guard-write: unreadable hook input ({exc})"
    if reason is None:
        return {}
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": reason}}


def main() -> int:
    """Console entry point: `guard-write` skips the full CLI's imports (it runs on every Write/Edit)."""
    if sys.argv[1:] == ["guard-write"]:
        print(json.dumps(hook_output(sys.stdin.buffer.read())))
        return 0
    from .cli import main as cli_main
    return cli_main()
