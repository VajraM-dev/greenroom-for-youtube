import httpx
import pytest

from greenroom.budget import BudgetExceeded, Ledger
from greenroom.cache import Cache
from greenroom.workspace import UserError
from greenroom.youtube import ApiError, YouTube

BUDGET = {"per_run_units": 1000, "daily_cap_units": 5000, "max_searches": 10}
TTL = {"search": 7, "videos": 3, "channels": 30}


def make(tmp_path, handler, budget=None):
    ledger = Ledger(tmp_path / "q.json", budget or BUDGET, today="2026-11-26")
    return YouTube(ledger, Cache(tmp_path / "c", TTL), "run1", key="TESTKEY", transport=httpx.MockTransport(handler))


SEARCH = {"items": [{"id": {"videoId": "vid00000001"}, "snippet": {"channelId": "UC1", "title": "T", "channelTitle": "C"}}]}


def test_search_parses_and_caches(tmp_path):
    calls = []

    def handler(req):
        calls.append(req.url.path)
        assert req.url.params["key"] == "TESTKEY"
        assert req.url.params["relevanceLanguage"] == "mr"
        return httpx.Response(200, json=SEARCH)

    yt = make(tmp_path, handler)
    first = yt.search("x", language="mr")
    second = yt.search("x", language="mr")
    assert first == second == [{"video_id": "vid00000001", "channel_id": "UC1", "title": "T", "channel_title": "C"}]
    assert len(calls) == 1 and yt.units == 100 and yt.cache_hits == 1
    assert yt.ledger.status("run1")["cache_hits"] == 1


def test_budget_refused_before_http(tmp_path):
    def handler(req):
        raise AssertionError("must not call the API")

    yt = make(tmp_path, handler, {"per_run_units": 50, "daily_cap_units": 5000, "max_searches": 10})
    with pytest.raises(BudgetExceeded):
        yt.search("x")


def test_http_error_reports_reason_without_key(tmp_path):
    def handler(req):
        return httpx.Response(403, json={"error": {"message": "quota", "errors": [{"reason": "quotaExceeded"}]}})

    with pytest.raises(ApiError) as e:
        make(tmp_path, handler).videos(["a"])
    assert e.value.detail["status"] == 403 and e.value.detail["reason"] == "quotaExceeded"
    assert "TESTKEY" not in str(e.value.detail)


def test_network_error_scrubs_key(tmp_path):
    def handler(req):
        raise httpx.ConnectError("failed for key=TESTKEY")

    with pytest.raises(ApiError) as e:
        make(tmp_path, handler).videos(["a"])
    assert "TESTKEY" not in str(e.value.detail)


def test_videos_chunks_and_hidden_stats(tmp_path):
    seen = []

    def handler(req):
        ids = req.url.params["id"].split(",")
        seen.append(len(ids))
        items = [{"id": i, "snippet": {"title": i, "channelId": "UC1"}, "statistics": {"viewCount": "10"}} for i in ids]
        return httpx.Response(200, json={"items": items})

    out = make(tmp_path, handler).videos([f"v{i}" for i in range(120)])
    assert seen == [50, 50, 20] and len(out) == 120
    assert out[0]["views"] == 10 and out[0]["likes"] == 0


def test_channel_by_handle(tmp_path):
    def handler(req):
        assert req.url.params["forHandle"] == "@vajratech"
        item = {"id": "UCx", "snippet": {"title": "V"}, "statistics": {"subscriberCount": "5"},
                "contentDetails": {"relatedPlaylists": {"uploads": "UUx"}}}
        return httpx.Response(200, json={"items": [item]})

    ch = make(tmp_path, handler).channel(handle="vajratech")
    assert ch["channel_id"] == "UCx" and ch["uploads_playlist"] == "UUx" and ch["subscribers"] == 5


def test_uploads_paginates(tmp_path):
    def handler(req):
        page = req.url.params.get("pageToken")
        ids = ["b"] if page else ["a"]
        body = {"items": [{"contentDetails": {"videoId": i}} for i in ids]}
        if not page:
            body["nextPageToken"] = "p2"
        return httpx.Response(200, json=body)

    assert make(tmp_path, handler).uploads("UUx", 10) == ["a", "b"]


def test_missing_key(tmp_path, monkeypatch):
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    with pytest.raises(ApiError) as e:
        YouTube(Ledger(tmp_path / "q.json", BUDGET), Cache(tmp_path, TTL), "r")
    assert e.value.detail["error"] == "MissingKey"


def test_channel_without_id_or_handle_is_user_error(tmp_path):
    def handler(req):
        raise AssertionError("must not call the API")

    with pytest.raises(UserError):
        make(tmp_path, handler).channel()
