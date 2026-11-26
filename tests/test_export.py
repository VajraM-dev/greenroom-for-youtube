import subprocess

import pytest

from greenroom.export import deliverables, export_item
from greenroom.versioning import file_stage
from greenroom.workspace import UserError, create_item

PACK = "# Packaging\nnotes\n## deliverable: title.txt\nमाझा शीर्षक\n## deliverable: tags.txt\na, b\n"
SCRIPT = "## deliverable: teleprompter.md\nHello\n## deliverable: tags.txt\nc, d\n"


def test_deliverables_parse():
    assert deliverables(PACK) == {"title.txt": "माझा शीर्षक\n", "tags.txt": "a, b\n"}


def test_export_later_stage_wins_and_manifest(tmp_path, git_env):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    d = create_item(tmp_path, "video", "pramod", "Hello", {"channel": "pramod"}, date="2026-11-26")
    file_stage(tmp_path, d, "packaging", PACK, [], "r", 0)
    file_stage(tmp_path, d, "script", SCRIPT, [], "r", 0)
    r = export_item(tmp_path, d)
    out = d / "exports" / "v1"
    assert r["version"] == 1 and (d / "exports" / "LATEST").read_text(encoding="utf-8").strip() == "v1"
    assert (out / "tags.txt").read_text(encoding="utf-8") == "c, d\n"
    assert (out / "title.txt").read_text(encoding="utf-8") == "माझा शीर्षक\n"
    assert "packaging: v1" in (out / "MANIFEST.md").read_text(encoding="utf-8")
    assert (out / "checklist.md").exists()
    assert export_item(tmp_path, d)["version"] == 2


def test_export_rejects_path_names(tmp_path):
    d = create_item(tmp_path, "video", "c", "X", {"channel": "c"}, date="2026-11-26")
    file_stage(tmp_path, d, "packaging", "## deliverable: title.txt\nT\n## deliverable: ../evil.txt\nx\n", [], "r", 0)
    with pytest.raises(UserError):
        export_item(tmp_path, d)
    assert not (d / "exports").exists()


def test_export_needs_title(tmp_path):
    d = create_item(tmp_path, "video", "c", "Y", {"channel": "c"}, date="2026-11-26")
    with pytest.raises(UserError):
        export_item(tmp_path, d)
