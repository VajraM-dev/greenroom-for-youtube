import io
import json
import sys

import pytest

from greenroom.cli import main
from greenroom.guard import write_decision


def hook(tmp_path, target, agent=None):
    data = {"cwd": str(tmp_path), "tool_name": "Write", "tool_input": {"file_path": str(target)}}
    if agent:
        data["agent_type"] = agent
    return write_decision(data)


@pytest.mark.parametrize("rel", [".git/hooks/pre-commit", ".claude/settings.json", "CLAUDE.md", "sub/claude.md",
                                 "profiles/x.yaml", "../outside.md"])
def test_protected_paths_denied(tmp_path, rel):
    assert hook(tmp_path, tmp_path / rel) is not None


def test_network_path_denied(tmp_path):
    assert "network" in hook(tmp_path, r"\\host\share\x.md")


def test_normal_main_session_write_allowed(tmp_path):
    assert hook(tmp_path, tmp_path / "notes" / "a.md") is None
    assert hook(tmp_path, "relative.md") is None


def test_greenroom_agents_only_write_cache(tmp_path):
    assert hook(tmp_path, tmp_path / ".cache" / "drafts" / "d.md", "greenroom:packager") is None
    assert hook(tmp_path, tmp_path / "videos" / "x.md", "greenroom:packager") is not None
    assert hook(tmp_path, tmp_path / "videos" / "x.md", "Explore") is None


def test_cli_prints_pretooluse_decision(tmp_path, monkeypatch, capsys):
    def call(data):
        monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(data.encode())))
        code = main(["guard-write"])
        return code, json.loads(capsys.readouterr().out)

    code, out = call(json.dumps({"cwd": str(tmp_path), "tool_input": {"file_path": str(tmp_path / ".git" / "x")}}))
    assert code == 0 and out["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert call(json.dumps({"cwd": str(tmp_path), "tool_input": {"file_path": str(tmp_path / "a.md")}})) == (0, {})
    assert call("not json")[1]["hookSpecificOutput"]["permissionDecision"] == "deny"
