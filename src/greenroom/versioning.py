"""Versioned stage files, HISTORY.md, INDEX.md and local git commits. Nothing is ever overwritten."""
from __future__ import annotations

import functools
import re
import subprocess
import tempfile
from pathlib import Path

import pendulum
import yaml

from .workspace import load_yaml

STAGE_PREFIX = {"source": "00", "demand": "01", "formats": "02", "packaging": "03", "script": "04",
                "cta": "05", "review": "07", "plan": "10"}
STAGE_ORDER = ["demand", "formats", "packaging", "script", "cta"]


def now_stamp() -> str:
    return pendulum.now().format("YYYY-MM-DDTHH:mm:ss")


def norm_stamp(stamp: str) -> str:
    """Older files have minute stamps; pad them so they compare with second stamps."""
    return stamp + ":00" if len(stamp) == 16 else stamp


def stage_file(stage: str, version: int) -> str:
    return f"{STAGE_PREFIX[stage]}-{stage}.v{version}.md"


def versions(item_dir: Path, stage: str) -> list[int]:
    pattern = re.compile(rf"^{STAGE_PREFIX[stage]}-{stage}\.v(\d+)\.md$")
    folder = item_dir / "stages"
    if not folder.exists():
        return []
    return sorted(int(m.group(1)) for p in folder.iterdir() if (m := pattern.match(p.name)))


def latest(item_dir: Path, stage: str) -> Path | None:
    found = versions(item_dir, stage)
    return item_dir / "stages" / stage_file(stage, found[-1]) if found else None


def split_front_matter(text: str) -> tuple[dict, str]:
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        if end != -1:
            return yaml.safe_load(text[4:end]) or {}, text[end + 5:].lstrip("\n")
    return {}, text


def render(meta: dict, body: str) -> str:
    return "---\n" + yaml.safe_dump(meta, allow_unicode=True, sort_keys=False) + "---\n\n" + body.rstrip() + "\n"


def append_history(item_dir: Path, line: str) -> Path:
    path = item_dir / "HISTORY.md"
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else ["# History", ""]
    lines.insert(2, f"- {line}")  # newest first
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


@functools.cache
def _no_hooks_dir() -> str:
    """An empty directory for core.hooksPath, removed when the process exits."""
    _no_hooks_dir.tmp = tempfile.TemporaryDirectory(prefix="greenroom-nohooks-")
    return _no_hooks_dir.tmp.name


def git_commit(ws: Path, paths: list[Path], message: str) -> str | None:
    """Commit to the workspace's local repo. Returns a warning instead of raising, so files are never lost."""
    # Never run repo hooks or an fsmonitor command: the workspace may contain files written from untrusted text.
    git = ["git", "-C", str(ws), "-c", f"core.hooksPath={_no_hooks_dir()}", "-c", "core.fsmonitor=false"]
    try:
        subprocess.run([*git, "add", "--", *[str(p) for p in paths]], check=True, capture_output=True, text=True)
        result = subprocess.run([*git, "commit", "-q", "-m", message], capture_output=True, text=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        return f"git unavailable: {getattr(exc, 'stderr', '') or exc}".strip()
    output = result.stdout + result.stderr
    if result.returncode != 0 and "nothing to commit" not in output:
        return f"git commit failed: {output.strip()}"
    return None


def status_of(item_dir: Path, settings: dict) -> str:
    if versions(item_dir, "review"):
        return "reviewed"
    if settings.get("youtube_url"):
        return "published"
    if (item_dir / "exports" / "LATEST").exists():
        return "exported"
    return "plan" if settings.get("kind") == "plan" else "draft"


def iter_items(ws: Path):
    """(item folder, its own settings.yaml) for every video and plan."""
    for top in ("videos", "plans"):
        for settings_path in sorted((ws / top).glob("*/*/settings.yaml")):
            yield settings_path.parent, load_yaml(settings_path)


def write_index(ws: Path) -> Path:
    rows = []
    for item, s in iter_items(ws):
        latest_file = item / "exports" / "LATEST"
        export = latest_file.read_text(encoding="utf-8").strip() if latest_file.exists() else "-"
        title = " ".join(str(s.get("title", "")).split()).replace("|", "/")  # one table row per item
        rows.append(f"| {item.parent.name} | {item.name[:10]} | {title} | {export} | {status_of(item, s)} | "
                    f"{s.get('youtube_url', '')} | `{item.relative_to(ws).as_posix()}` |")
    path = ws / "videos" / "INDEX.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# Index\n\n| Channel | Date | Title | Export | Status | URL | Folder |\n"
                    "|---|---|---|---|---|---|---|\n" + "\n".join(rows) + "\n", encoding="utf-8")
    return path


def stale_stages(item_dir: Path, settings: dict | None = None) -> list[str]:
    """Stages whose latest version was created before the latest version of an earlier stage (source first).
    Stages switched off in the effective `settings` are skipped."""
    stale, newest = [], ""
    depths = (settings or {}).get("stages", {})
    for stage in ("source", *STAGE_ORDER):
        path = latest(item_dir, stage)
        off = settings is not None and stage != "source" and depths.get(stage, "off") in ("off", False, None)
        if not path or off:
            continue
        created = norm_stamp(str(split_front_matter(path.read_text(encoding="utf-8"))[0].get("created", "")))
        if created < newest:
            stale.append(stage)
        newest = max(newest, created)
    return stale


def export_stale(item_dir: Path) -> bool:
    """True when the latest export's MANIFEST does not list every current latest stage file."""
    latest_file = item_dir / "exports" / "LATEST"
    if not latest_file.exists():
        return False
    manifest = item_dir / "exports" / latest_file.read_text(encoding="utf-8").strip() / "MANIFEST.md"
    text = manifest.read_text(encoding="utf-8") if manifest.exists() else ""
    return any((p := latest(item_dir, stage)) and f"({p.name})" not in text for stage in ("source", *STAGE_ORDER))


def record(ws: Path, item_dir: Path, event: str, paths: list[Path], message: str) -> str | None:
    history = append_history(item_dir, f"{now_stamp()} · {event}")
    index = write_index(ws)
    return git_commit(ws, [*paths, history, index], message)


def file_stage(ws: Path, item_dir: Path, stage: str, body: str, based_on: list[str], reason: str,
               api_units: int = 0, extra_paths: tuple[Path, ...] = ()) -> dict:
    version = (versions(item_dir, stage) or [0])[-1] + 1
    meta = {"channel": item_dir.parent.name, "video": item_dir.name, "stage": stage, "version": version,
            "created": now_stamp(), "based_on": based_on, "reason": reason, "api_units": api_units}
    path = item_dir / "stages" / stage_file(stage, version)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(meta, body), encoding="utf-8")
    warning = record(ws, item_dir, f"{stage} v{version} · {reason} · {api_units} units", [path, *extra_paths],
                     f"{meta['channel']}/{item_dir.name}: {stage} v{version}")
    return {"path": path.relative_to(ws).as_posix(), "version": version, "git_warning": warning}


def next_stage(item_dir: Path, settings: dict) -> dict:
    stages = settings.get("stages", {})
    for stage in STAGE_ORDER:
        depth = stages.get(stage, "off")
        if depth not in ("off", False, None) and not versions(item_dir, stage):
            return {"stage": stage, "depth": depth}
    return {"stage": "export", "depth": None}
