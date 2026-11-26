import subprocess

from greenroom.versioning import file_stage, latest, next_stage, split_front_matter, versions, write_index
from greenroom.workspace import create_item, load_yaml

STAGES = {"demand": "light", "formats": "off", "packaging": "full", "script": "light", "cta": "off"}


def ws_with_item(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    item = create_item(tmp_path, "video", "pramod", "Hello", {"channel": "pramod", "stages": STAGES}, date="2026-11-26")
    return tmp_path, item


def test_file_stage_versions_and_front_matter(tmp_path, git_env):
    ws, d = ws_with_item(tmp_path)
    r1 = file_stage(ws, d, "packaging", "body one", ["01-demand.v1"], "first", 0)
    r2 = file_stage(ws, d, "packaging", "body two", [], "user: more story-led", 0)
    assert (r1["version"], r2["version"]) == (1, 2) and versions(d, "packaging") == [1, 2]
    meta, body = split_front_matter(latest(d, "packaging").read_text(encoding="utf-8"))
    assert meta["version"] == 2 and meta["reason"] == "user: more story-led" and meta["channel"] == "pramod"
    assert body.strip() == "body two"
    assert (d / "stages" / "03-packaging.v1.md").exists()
    history = (d / "HISTORY.md").read_text(encoding="utf-8").splitlines()
    assert "packaging v2" in history[2] and "packaging v1" in history[3]
    log = subprocess.run(["git", "-C", str(ws), "log", "--oneline"], capture_output=True, text=True).stdout
    assert "pramod/2026-11-26_hello: packaging v2" in log
    assert r2["git_warning"] is None


def test_next_stage_skips_off_and_done(tmp_path, git_env):
    ws, d = ws_with_item(tmp_path)
    s = load_yaml(d / "settings.yaml")
    assert next_stage(d, s) == {"stage": "demand", "depth": "light"}
    file_stage(ws, d, "demand", "x", [], "r", 0)
    assert next_stage(d, s) == {"stage": "packaging", "depth": "full"}
    file_stage(ws, d, "packaging", "x", [], "r", 0)
    file_stage(ws, d, "script", "x", [], "r", 0)
    assert next_stage(d, s) == {"stage": "export", "depth": None}


def test_index_lists_items(tmp_path, git_env):
    ws, _ = ws_with_item(tmp_path)
    assert "| pramod | 2026-11-26 | Hello | - | draft |" in write_index(ws).read_text(encoding="utf-8")


def test_git_failure_is_warning_not_error(tmp_path):
    d = create_item(tmp_path, "video", "c", "No Git", {"channel": "c"}, date="2026-11-26")
    r = file_stage(tmp_path, d, "demand", "x", [], "r", 0)
    assert (d / "stages" / "01-demand.v1.md").exists() and r["git_warning"]


def test_next_stage_treats_yaml_false_as_off(tmp_path, git_env):
    ws, d = ws_with_item(tmp_path)
    s = {"stages": {"demand": False, "formats": None, "packaging": "light"}}
    assert next_stage(d, s) == {"stage": "packaging", "depth": "light"}


def test_index_title_stays_on_one_row(tmp_path):
    create_item(tmp_path, "video", "pramod", "Line one\nline | two", {"channel": "pramod"}, date="2026-11-26")
    rows = [r for r in write_index(tmp_path).read_text(encoding="utf-8").splitlines() if "pramod" in r]
    assert len(rows) == 1 and "Line one line / two" in rows[0]


def test_git_commit_skips_repo_hooks(tmp_path, git_env):
    ws, d = ws_with_item(tmp_path)
    hook = ws / ".git" / "hooks" / "pre-commit"
    hook.write_text("#!/bin/sh\ntouch hook-ran\nexit 1\n", encoding="utf-8")
    hook.chmod(0o755)
    assert file_stage(ws, d, "packaging", "body", [], "first", 0)["git_warning"] is None
    assert not (ws / "hook-ran").exists()


def test_now_stamp_has_seconds_and_old_stamps_still_compare(tmp_path, git_env, monkeypatch):
    import re

    from greenroom import versioning
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d", versioning.now_stamp())
    ws, item = ws_with_item(tmp_path)
    stamps = iter([s for s in ("2026-01-01T10:05", "2026-01-01T10:05:00", "2026-01-01T10:05:30") for _ in "ab"])  # created + HISTORY
    monkeypatch.setattr(versioning, "now_stamp", lambda: next(stamps))
    file_stage(ws, item, "source", "s", [], "r")  # old minute-only stamp
    file_stage(ws, item, "demand", "d", [], "r")  # same instant, new format: not stale
    assert versioning.stale_stages(item) == []
    file_stage(ws, item, "source", "s2", [], "r")
    assert versioning.stale_stages(item) == ["demand"]


def test_stale_stages_skips_off_stages(tmp_path, git_env, monkeypatch):
    from greenroom import versioning
    ws, item = ws_with_item(tmp_path)
    stamps = iter(f"2026-01-0{i}T00:00:00" for i in range(1, 10))
    monkeypatch.setattr(versioning, "now_stamp", lambda: next(stamps))
    file_stage(ws, item, "packaging", "p", [], "r")
    file_stage(ws, item, "source", "s", [], "r")
    assert versioning.stale_stages(item, {"stages": STAGES}) == ["packaging"]
    assert versioning.stale_stages(item, {"stages": {**STAGES, "packaging": "off"}}) == []
