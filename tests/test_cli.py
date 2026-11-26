import json
import subprocess

import pytest

from ytstudio.cli import main, video_id


def run(capsys, *argv):
    code = main(list(argv))
    return code, json.loads(capsys.readouterr().out)


@pytest.fixture
def ws(tmp_path, monkeypatch, git_env):
    monkeypatch.chdir(tmp_path)
    return tmp_path


def add_pramod(capsys):
    return run(capsys, "channel", "add", "--name", "pramod", "--handle", "@pramodkulkarniblogs", "--type", "blog",
               "--language", "mr", "--script-style", "devanagari", "--niche", "retirement stories",
               "--no-lookup", "--channel-id", "UCtest")


def test_full_light_flow(ws, capsys):
    assert run(capsys, "workspace", "init")[0] == 0
    code, prof = add_pramod(capsys)
    assert code == 0 and prof["stages"]["demand"] == "light"
    (ws / "post.md").write_text("# निवृत्तीचे धडे\n\nकथा", encoding="utf-8")
    code, new = run(capsys, "video", "new", "--channel", "pramod", "--input", "post.md")
    assert code == 0 and new["next"] == {"stage": "demand", "depth": "light"}
    item = new["item"]
    assert item.startswith("videos/pramod/")
    for stage in ("demand", "formats"):
        assert run(capsys, "settings", "set", "--item", item, "--key", f"stages.{stage}", "--value", "off",
                   "--reason", "skip in test")[0] == 0
    draft = ws / ".cache" / "drafts" / "d.md"
    draft.parent.mkdir(parents=True)
    draft.write_text("## deliverable: title.txt\nनिवृत्तीचे धडे\n", encoding="utf-8")
    assert run(capsys, "stage", "file", "--item", item, "--stage", "packaging", "--draft", str(draft), "--reason", "first")[0] == 0
    assert run(capsys, "video", "next", "--item", item)[1]["next"]["stage"] == "script"
    code, exp = run(capsys, "export", "--item", item)
    assert code == 0 and "title.txt" in exp["files"]
    log = subprocess.run(["git", "log", "--oneline"], capture_output=True, text=True, cwd=ws).stdout
    assert "export v1" in log and "profiles: add pramod" in log and "set stages.demand" in log


def test_plan_promotion(ws, capsys):
    run(capsys, "workspace", "init")
    run(capsys, "channel", "add", "--name", "vajratech", "--handle", "@vajratech", "--type", "educational",
        "--niche", "AI", "--no-lookup")
    code, plan = run(capsys, "plan", "new", "--channel", "vajratech", "--idea", "AI PM course")
    assert code == 0
    draft = ws / "plan.md"
    draft.write_text("# AI PM course\n\n## Episodes\n\n### Episode 1: What an AI PM does\nConcept one\n\n"
                     "### Episode 2: Evals for PMs\nConcept two\n\n## Production order\n1, 2\n", encoding="utf-8")
    run(capsys, "stage", "file", "--item", plan["item"], "--stage", "plan", "--draft", str(draft), "--reason", "v1")
    code, vid = run(capsys, "video", "new", "--channel", "vajratech", "--from-plan", f"{plan['item']}#ep2")
    assert code == 0 and vid["title"] == "Evals for PMs"
    src = (ws / vid["item"] / "stages" / "00-source.v1.md").read_text(encoding="utf-8")
    assert "Concept two" in src and "Production order" not in src and "Concept one" not in src


def test_learnings_add(ws, capsys):
    run(capsys, "workspace", "init")
    add_pramod(capsys)
    assert run(capsys, "learnings", "add", "--channel", "pramod", "--item", "x", "--text", "story-led titles win")[0] == 0
    assert "story-led titles win" in (ws / "profiles" / "pramod-learnings.md").read_text(encoding="utf-8")


def test_errors_are_json_with_exit_codes(ws, capsys):
    run(capsys, "workspace", "init")
    code, out = run(capsys, "video", "new", "--channel", "ghost", "--input", "x")
    assert code == 2 and out["error"] == "UserError"


def test_api_usage_needs_no_key(ws, capsys, monkeypatch):
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    run(capsys, "workspace", "init")
    code, out = run(capsys, "api", "usage", "--run", "r1")
    assert code == 0 and out["usage"]["daily_units"] == 0


def test_api_without_key_exits_4(ws, capsys, monkeypatch):
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    run(capsys, "workspace", "init")
    code, out = run(capsys, "api", "search", "--run", "r1", "--q", "x")
    assert code == 4 and out["error"] == "MissingKey"


def test_doctor_never_prints_key(ws, capsys, monkeypatch):
    monkeypatch.setenv("YOUTUBE_API_KEY", "SECRETKEY")
    code, out = run(capsys, "doctor")
    assert out["youtube_api_key_set"] is True and "SECRETKEY" not in json.dumps(out)


@pytest.mark.parametrize("url", [
    "https://youtu.be/Ar2DXQorEm4?si=abc",
    "https://www.youtube.com/watch?v=Ar2DXQorEm4&t=1",
    "https://www.youtube.com/shorts/Ar2DXQorEm4",
])
def test_video_id(url):
    assert video_id(url) == "Ar2DXQorEm4"
