"""YouTube API quota ledger: per-run and daily caps, checked before every call."""
from __future__ import annotations

import json
from pathlib import Path

import pendulum
from filelock import FileLock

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
        self.lock = FileLock(str(path) + ".lock")
        self.per_run = int(budget["per_run_units"])
        self.daily_cap = int(budget["daily_cap_units"])
        self.max_searches = int(budget["max_searches"])
        self._today = today

    def _load(self) -> dict:
        today = self._today or pacific_today()
        data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}
        if data.get("date") != today:
            data = {"date": today, "daily_units": 0, "runs": {}}
        return data

    def _save(self, data: dict) -> None:
        self.path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def _status(self, data: dict, run_id: str) -> dict:
        run = data["runs"].get(run_id, {"units": 0, "searches": 0})
        return {
            "date": data["date"],
            "run_units": run["units"], "per_run_units": self.per_run,
            "run_searches": run["searches"], "max_searches": self.max_searches,
            "daily_units": data["daily_units"], "daily_cap_units": self.daily_cap,
        }

    def status(self, run_id: str) -> dict:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.lock:
            return self._status(self._load(), run_id)

    def charge(self, run_id: str, endpoint: str) -> int:
        """Reserve units for one call; raise BudgetExceeded (spending nothing) if any cap would be crossed."""
        cost = COSTS[endpoint]
        self.path.parent.mkdir(parents=True, exist_ok=True)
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
