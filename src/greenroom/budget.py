"""YouTube API quota ledger: per-run and daily caps, checked before every call."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pendulum
from filelock import FileLock

from .workspace import UserError

COSTS = {"search": 100, "videos": 1, "channels": 1, "playlistItems": 1}


class BudgetExceeded(Exception):
    def __init__(self, detail: dict):
        super().__init__(detail["message"])
        self.detail = detail


def pacific_today() -> str:
    # Google resets YouTube Data API quota at midnight Pacific time.
    return pendulum.now("America/Los_Angeles").to_date_string()


class Ledger:
    def __init__(self, path: Path, budget: dict, today: str | None = None):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = FileLock(str(path) + ".lock")
        # Clamped: settings can be edited, but never past Google's free 10,000 units/day.
        self.daily_cap = min(int(budget["daily_cap_units"]), 10000)
        self.per_run = min(int(budget["per_run_units"]), self.daily_cap)
        self.max_searches = int(budget["max_searches"])
        self._today = today

    def _load(self) -> dict:
        today = self._today or pacific_today()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}
        except ValueError:
            # Never reset silently: that would forget today's spend and let runs exceed the daily cap.
            raise UserError(f"{self.path} is corrupt; fix the JSON or delete the file (deleting forgets today's API spend)") from None
        if data.get("date") != today:
            data = {"date": today, "daily_units": 0, "runs": {}}
        return data

    def _save(self, data: dict) -> None:
        tmp = self.path.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)  # atomic: a crash mid-write never leaves a corrupt ledger

    def _status(self, data: dict, run_id: str) -> dict:
        run = data["runs"].get(run_id, {"units": 0, "searches": 0})
        return {
            "date": data["date"],
            "run_units": run["units"], "per_run_units": self.per_run,
            "run_searches": run["searches"], "max_searches": self.max_searches,
            "daily_units": data["daily_units"], "daily_cap_units": self.daily_cap,
            "cache_hits": run.get("cache_hits", 0),
        }

    def status(self, run_id: str) -> dict:
        with self.lock:
            return self._status(self._load(), run_id)

    def hit(self, run_id: str) -> None:
        """Count one cache hit for the run (free, but shown in `api usage`)."""
        with self.lock:
            data = self._load()
            run = data["runs"].setdefault(run_id, {"units": 0, "searches": 0})
            run["cache_hits"] = run.get("cache_hits", 0) + 1
            self._save(data)

    def charge(self, run_id: str, endpoint: str) -> int:
        """Reserve units for one call; raise BudgetExceeded (spending nothing) if any cap would be crossed."""
        cost = COSTS[endpoint]
        with self.lock:
            data = self._load()
            run = data["runs"].setdefault(run_id, {"units": 0, "searches": 0})
            limits = []
            if run["units"] + cost > self.per_run:
                limits.append("per_run_units")
            if data["daily_units"] + cost > self.daily_cap:
                limits.append("daily_cap_units")
            if endpoint == "search" and run["searches"] >= self.max_searches:
                limits.append("max_searches")
            if limits:
                raise BudgetExceeded({
                    "error": "BudgetExceeded", "limits": limits, "endpoint": endpoint, "cost": cost,
                    "message": f"{endpoint} ({cost} units) would exceed {', '.join(limits)}",
                    **self._status(data, run_id),
                })
            run["units"] += cost
            if endpoint == "search":
                run["searches"] += 1
            data["daily_units"] += cost
            self._save(data)
        return cost
