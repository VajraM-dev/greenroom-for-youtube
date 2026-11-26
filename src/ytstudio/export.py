"""Snapshot the latest stage versions into exports/vN/. Deliverables come from '## deliverable: <file>' blocks."""
from __future__ import annotations

import re
from pathlib import Path

from . import TEMPLATES
from .versioning import latest, now_stamp, record, split_front_matter
from .workspace import UserError

DELIVERABLE = re.compile(r"^## deliverable: (\S+)[ \t]*$", re.M)
SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
MANIFEST_STAGES = ["source", "demand", "formats", "packaging", "script", "cta"]
EXPORT_STAGES = {"packaging", "script", "cta"}  # later stages override earlier files of the same name


def deliverables(body: str) -> dict[str, str]:
    parts = DELIVERABLE.split(body)
    return {parts[i]: parts[i + 1].strip() + "\n" for i in range(1, len(parts), 2)}


def export_item(ws: Path, item_dir: Path) -> dict:
    files: dict[str, str] = {}
    manifest = []
    for stage in MANIFEST_STAGES:
        path = latest(item_dir, stage)
        if not path:
            continue
        meta, body = split_front_matter(path.read_text(encoding="utf-8"))
        manifest.append(f"- {stage}: v{meta.get('version')} ({path.name})")
        if stage in EXPORT_STAGES:
            files.update(deliverables(body))
    if "title.txt" not in files:
        raise UserError("nothing to export: no '## deliverable: title.txt' block in the packaging stage")
    bad = [name for name in files if not SAFE_NAME.match(name)]
    if bad:  # stage files are model-written; never let them choose paths
        raise UserError(f"unsafe deliverable names: {bad}")

    exports = item_dir / "exports"
    taken = [int(p.name[1:]) for p in exports.glob("v*") if p.name[1:].isdigit()]
    version = max(taken, default=0) + 1
    out = exports / f"v{version}"
    out.mkdir(parents=True)
    for name, content in files.items():
        (out / name).write_text(content, encoding="utf-8")
    (out / "checklist.md").write_text((TEMPLATES / "checklist.md").read_text(encoding="utf-8"), encoding="utf-8")
    (out / "MANIFEST.md").write_text(f"# Export v{version}\n\nBuilt {now_stamp()} from:\n\n" + "\n".join(manifest) + "\n",
                                     encoding="utf-8")
    latest_file = exports / "LATEST"
    latest_file.write_text(f"v{version}\n", encoding="utf-8")
    warning = record(ws, item_dir, f"export v{version} · {len(files)} deliverables", [out, latest_file],
                     f"{item_dir.parent.name}/{item_dir.name}: export v{version}")
    return {"path": out.relative_to(ws).as_posix(), "version": version,
            "files": sorted([*files, "checklist.md", "MANIFEST.md"]), "git_warning": warning}
