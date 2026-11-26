"""Disk cache for API responses with per-kind TTLs. Cache hits cost zero quota."""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path


class Cache:
    def __init__(self, root: Path, ttl_days: dict):
        self.root = root
        self.ttl_days = ttl_days

    def _path(self, kind: str, params: dict) -> Path:
        raw = json.dumps(params, sort_keys=True, ensure_ascii=False).encode("utf-8")
        return self.root / kind / f"{hashlib.sha256(raw).hexdigest()[:32]}.json"

    def get(self, kind: str, params: dict, now: float | None = None):
        path = self._path(kind, params)
        if not path.exists():
            return None
        try:
            entry = json.loads(path.read_text(encoding="utf-8"))
            stored_at, body = entry["stored_at"], entry["body"]
        except (OSError, ValueError, KeyError, TypeError):
            return None  # corrupt or vanished entry: treat as a miss
        now = time.time() if now is None else now
        if now - stored_at > self.ttl_days[kind] * 86400:
            return None
        return body

    def put(self, kind: str, params: dict, body, now: float | None = None) -> None:
        path = self._path(kind, params)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(f".{os.getpid()}.tmp")
        entry = {"stored_at": time.time() if now is None else now, "params": params, "body": body}
        tmp.write_text(json.dumps(entry, ensure_ascii=False), encoding="utf-8")
        try:
            os.replace(tmp, path)  # atomic: parallel agents never read half-written files
        except PermissionError:
            tmp.unlink(missing_ok=True)  # Windows: another process has the target open; skip this write
