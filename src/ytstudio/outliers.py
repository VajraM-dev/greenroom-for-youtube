"""Outlier maths: a video's views divided by its own channel's median views."""
from __future__ import annotations

from statistics import median


def baseline(videos: list[dict]) -> float:
    views = [v["views"] for v in videos if v.get("views", 0) > 0]
    return float(median(views)) if views else 0.0


def score(videos: list[dict], base: float) -> list[dict]:
    scored = [{**v, "outlier_ratio": round(v["views"] / base, 2) if base else None} for v in videos]
    return sorted(scored, key=lambda v: v["outlier_ratio"] or 0, reverse=True)


def channel_outliers(yt, channel_id: str, sample: int = 50, min_ratio: float = 3.0) -> dict:
    # shortcut: median of the last `sample` uploads mixes Shorts and long-form; split by duration if Shorts skew baselines.
    ch = yt.channel(channel_id=channel_id)
    vids = yt.videos(yt.uploads(ch["uploads_playlist"], sample))
    base = baseline(vids)
    scored = score(vids, base)
    return {
        "channel": ch, "sample_size": len(vids), "baseline_median_views": base,
        "outliers": [v for v in scored if (v["outlier_ratio"] or 0) >= min_ratio][:10],
        "weakest": scored[-3:],
    }


def keyword_research(yt, q: str, language: str | None = None, region: str | None = None,
                     max_results: int = 25, max_channels: int = 5, min_ratio: float = 3.0) -> dict:
    """Search once (100 units), then judge results against their own channels (~3 units per channel)."""
    hits = yt.search(q, max_results=max_results, language=language, region=region)
    vids = yt.videos([h["video_id"] for h in hits])
    channels: list[str] = []
    for v in sorted(vids, key=lambda v: v["views"], reverse=True):
        if v["channel_id"] not in channels:
            channels.append(v["channel_id"])
    reports = {cid: channel_outliers(yt, cid, min_ratio=min_ratio) for cid in channels[:max_channels]}
    for v in vids:
        base = reports[v["channel_id"]]["baseline_median_views"] if v["channel_id"] in reports else 0
        v["outlier_ratio"] = round(v["views"] / base, 2) if base else None
    return {
        "query": q,
        "videos": sorted(vids, key=lambda v: v["outlier_ratio"] or 0, reverse=True),
        "channels": list(reports.values()),
    }


def playlist_report(yt, playlist_id: str, max_items: int = 200) -> dict:
    """Rank a past series (e.g. a course playlist) against its channel's median."""
    vids = yt.videos(yt.uploads(playlist_id, max_items))
    if not vids:
        return {"playlist_id": playlist_id, "baseline_median_views": 0.0, "videos": []}
    base = channel_outliers(yt, vids[0]["channel_id"])["baseline_median_views"]
    return {"playlist_id": playlist_id, "baseline_median_views": base, "videos": score(vids, base)}
