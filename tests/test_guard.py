import io
import json
import sys

import pytest

from greenroom.cli import main
from greenroom.guard import write_decision


@pytest.fixture(autouse=True)
def no_project_env(monkeypatch):
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)


def hook(tmp_path, target, agent=None):
    data = {"cwd": str(tmp_path), "tool_name": "Write", "tool_input": {"file_path": str(target)}}
    if agent:
        data["agent_type"] = agent
    return write_decision(data)


@pytest.mark.parametrize("rel", [".git/hooks/pre-commit", ".GIT/config", "sub/.git/config"])
def test_git_dir_denied_for_everyone(tmp_path, rel):
    assert hook(tmp_path, tmp_path / rel) is not None


@pytest.mark.parametrize("rel", [".claude/settings.json", "CLAUDE.md", "profiles/x.yaml", "../outside.md"])
def test_greenroom_agent_denied_outside_cache(tmp_path, rel):
    assert hook(tmp_path, tmp_path / rel, "greenroom:research-synth") is not None
    assert hook(tmp_path, tmp_path / rel) is None  # main session: normal permission flow


def test_project_dir_env_wins(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    data = {"cwd": str(tmp_path / "sub"), "tool_input": {"file_path": str(tmp_path / ".cache" / "a.md")},
            "agent_type": "greenroom:packager"}
    assert write_decision(data) is None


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
