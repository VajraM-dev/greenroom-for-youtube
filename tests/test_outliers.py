from greenroom.outliers import baseline, keyword_research, playlist_report, score


def test_baseline_median_ignores_zero():
    assert baseline([{"views": 0}, {"views": 10}, {"views": 30}, {"views": 20}]) == 20.0


def test_score_sorted():
    assert [v["outlier_ratio"] for v in score([{"views": 10}, {"views": 100}], 10.0)] == [10.0, 1.0]


class FakeYT:
    DATA = {
        "a": {"video_id": "a", "channel_id": "C1", "views": 900},
        "b": {"video_id": "b", "channel_id": "C2", "views": 50},
        "c1a": {"video_id": "c1a", "channel_id": "C1", "views": 100},
        "c1b": {"video_id": "c1b", "channel_id": "C1", "views": 100},
        "c2a": {"video_id": "c2a", "channel_id": "C2", "views": 100},
    }

    def search(self, q, max_results=25, language=None, region=None):
        return [{"video_id": "a"}, {"video_id": "b"}]

    def videos(self, ids):
        return [dict(self.DATA[i]) for i in ids if i in self.DATA]

    def channel(self, channel_id=None, handle=None):
        return {"channel_id": channel_id, "title": channel_id, "uploads_playlist": f"UU{channel_id}"}

    def uploads(self, playlist_id, max_items=50):
        return {"UUC1": ["c1a", "c1b", "a"], "UUC2": ["c2a", "b"], "PL1": ["a", "c1a"]}[playlist_id]


def test_keyword_research_ratios():
    r = keyword_research(FakeYT(), "q", max_channels=5)
    assert {v["video_id"]: v["outlier_ratio"] for v in r["videos"]} == {"a": 9.0, "b": 0.67}
    assert r["videos"][0]["video_id"] == "a"


def test_keyword_research_limits_channels():
    r = keyword_research(FakeYT(), "q", max_channels=1)
    assert {v["video_id"]: v["outlier_ratio"] for v in r["videos"]}["b"] is None


def test_playlist_report():
    r = playlist_report(FakeYT(), "PL1")
    assert r["baseline_median_views"] == 100.0 and r["videos"][0]["video_id"] == "a"
