"""Workspace layout: YAML IO, settings merging, slugs, item folders. The workspace is the current directory."""
from __future__ import annotations

import re
from pathlib import Path

import pendulum
import yaml
from anyascii import anyascii


class UserError(Exception):
    """Bad input from the user; the CLI exits 2."""


def load_yaml(path: Path) -> dict:
    if not path.exists():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def dump_yaml(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")


def deep_merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for key, value in over.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def slugify(text: str, max_len: int = 60) -> str:
    # ASCII slugs: Devanagari folder names break some Windows tools.
    s = re.sub(r"[^a-z0-9]+", "-", anyascii(text).lower()).strip("-")
    return s[:max_len].rstrip("-") or "untitled"


def profile_path(ws: Path, channel: str) -> Path:
    return ws / "profiles" / f"{channel}.yaml"


def load_profile(ws: Path, channel: str) -> dict:
    path = profile_path(ws, channel)
    if not path.exists():
        raise UserError(f"unknown channel profile '{channel}' (expected {path})")
    return load_yaml(path)


def effective_settings(ws: Path, item_dir: Path) -> dict:
    """profiles/_defaults.yaml overlaid with the item's settings.yaml."""
    return deep_merge(load_yaml(ws / "profiles" / "_defaults.yaml"), load_yaml(item_dir / "settings.yaml"))


def create_item(ws: Path, kind: str, channel: str, title: str, settings: dict, date: str | None = None) -> Path:
    base = ws / ("videos" if kind == "video" else "plans") / channel
    date = date or pendulum.now().to_date_string()
    slug = slugify(title)
    item = base / f"{date}_{slug}"
    n = 2
    while item.exists():
        item = base / f"{date}_{slug}-{n}"
        n += 1
    dump_yaml(item / "settings.yaml", {**settings, "kind": kind, "title": title})
    return item
