import pytest

from greenroom.budget import BudgetExceeded, Ledger
from greenroom.workspace import UserError

B = {"per_run_units": 150, "daily_cap_units": 250, "max_searches": 10}


def ledger(tmp_path, budget=B, today="2026-11-26"):
    return Ledger(tmp_path / "quota.json", budget, today=today)


def test_charges_accumulate(tmp_path):
    l = ledger(tmp_path)
    assert l.charge("r1", "search") == 100
    l.charge("r1", "videos")
    s = l.status("r1")
    assert (s["run_units"], s["run_searches"], s["daily_units"]) == (101, 1, 101)


def test_per_run_cap_refuses_without_spending(tmp_path):
    l = ledger(tmp_path)
    l.charge("r1", "search")
    with pytest.raises(BudgetExceeded) as e:
        l.charge("r1", "search")
    assert e.value.detail["limits"] == ["per_run_units"]
    assert l.status("r1")["daily_units"] == 100


def test_daily_cap_spans_runs(tmp_path):
    l = ledger(tmp_path)
    l.charge("r1", "search")
    l.charge("r2", "search")
    with pytest.raises(BudgetExceeded) as e:
        l.charge("r3", "search")
    assert e.value.detail["limits"] == ["daily_cap_units"]


def test_max_searches(tmp_path):
    l = ledger(tmp_path, {"per_run_units": 1000, "daily_cap_units": 1000, "max_searches": 1})
    l.charge("r1", "search")
    with pytest.raises(BudgetExceeded) as e:
        l.charge("r1", "search")
    assert e.value.detail["limits"] == ["max_searches"]


def test_persists_and_rolls_over(tmp_path):
    ledger(tmp_path).charge("r1", "search")
    assert ledger(tmp_path).status("r1")["daily_units"] == 100
    assert ledger(tmp_path, today="2026-11-27").status("r1")["daily_units"] == 0


def test_cache_hits_per_run(tmp_path):
    l = ledger(tmp_path)
    l.hit("r1")
    l.hit("r1")
    assert (l.status("r1")["cache_hits"], l.status("r2")["cache_hits"]) == (2, 0)


def test_corrupt_ledger_is_an_error_not_a_reset(tmp_path):
    (tmp_path / "quota.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(UserError, match="quota.json"):
        ledger(tmp_path).charge("r1", "search")
    assert (tmp_path / "quota.json").read_text(encoding="utf-8") == "{not json"


def test_caps_are_clamped(tmp_path):
    l = ledger(tmp_path, {"per_run_units": 99999, "daily_cap_units": 50000, "max_searches": 10})
    assert l.daily_cap == 10000 and l.per_run == 10000
    l = ledger(tmp_path, {"per_run_units": 6000, "daily_cap_units": 5000, "max_searches": 10})
    assert l.per_run == 5000
