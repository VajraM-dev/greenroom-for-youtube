"""YouTube Data API v3 client. Each network call: cache lookup, then budget charge, then HTTP."""
from __future__ import annotations

import os

import httpx

from .budget import Ledger
from .cache import Cache
from .workspace import UserError

BASE_URL = "https://www.googleapis.com/youtube/v3/"
CACHE_KIND = {"search": "search", "videos": "videos", "channels": "channels", "playlistItems": "videos"}


class ApiError(Exception):
    def __init__(self, detail: dict):
        super().__init__(detail.get("message", str(detail)))
        self.detail = detail


def _int(stats: dict, key: str) -> int:
    return int(stats.get(key) or 0)  # hidden counts are absent


class YouTube:
    def __init__(self, ledger: Ledger, cache: Cache, run_id: str, key: str | None = None, transport=None):
        self.key = key or os.environ.get("YOUTUBE_API_KEY")
        if not self.key:
            raise ApiError({"error": "MissingKey", "message": "Set YOUTUBE_API_KEY as an environment variable (see README)."})
        self.ledger, self.cache, self.run_id = ledger, cache, run_id
        self.client = httpx.Client(base_url=BASE_URL, timeout=20, transport=transport)
        self.units = 0
        self.cache_hits = 0

    def _scrub(self, text: str) -> str:
        return text.replace(self.key, "***")

    def _get(self, endpoint: str, params: dict) -> dict:
        cache_params = {"endpoint": endpoint, **params}
        cached = self.cache.get(CACHE_KIND[endpoint], cache_params)
        if cached is not None:
            self.cache_hits += 1
            self.ledger.hit(self.run_id)
            return cached
        self.units += self.ledger.charge(self.run_id, endpoint)
        try:
            resp = self.client.get(endpoint, params={**params, "key": self.key})
        except httpx.HTTPError as exc:
            raise ApiError({"error": "NetworkError", "endpoint": endpoint, "message": self._scrub(str(exc))}) from None
        if resp.status_code != 200:
            try:
                err = resp.json().get("error", {})
            except ValueError:
                err = {"message": resp.text[:300]}
            raise ApiError({
                "error": "HttpError", "endpoint": endpoint, "status": resp.status_code,
                "message": self._scrub(err.get("message", "")),
                "reason": (err.get("errors") or [{}])[0].get("reason"),
            })
        body = resp.json()
        self.cache.put(CACHE_KIND[endpoint], cache_params, body)
        return body

    def search(self, q: str, max_results: int = 25, language: str | None = None, region: str | None = None) -> list[dict]:
        params = {"part": "snippet", "q": q, "type": "video", "maxResults": max_results}
        if language:
            params["relevanceLanguage"] = language
        if region:
            params["regionCode"] = region
        body = self._get("search", params)
        return [
            {"video_id": it["id"]["videoId"], "channel_id": it["snippet"]["channelId"],
             "title": it["snippet"]["title"], "channel_title": it["snippet"]["channelTitle"]}
            for it in body.get("items", []) if it.get("id", {}).get("videoId")
        ]

    def videos(self, ids: list[str]) -> list[dict]:
        out = []
        for i in range(0, len(ids), 50):
            body = self._get("videos", {"part": "snippet,statistics,contentDetails", "id": ",".join(ids[i:i + 50])})
            for it in body.get("items", []):
                st, sn = it.get("statistics", {}), it["snippet"]
                out.append({
                    "video_id": it["id"], "title": sn["title"], "channel_id": sn["channelId"],
                    "channel_title": sn.get("channelTitle", ""), "published_at": sn.get("publishedAt"),
                    "duration": it.get("contentDetails", {}).get("duration"),
                    "views": _int(st, "viewCount"), "likes": _int(st, "likeCount"), "comments": _int(st, "commentCount"),
                })
        return out

    def channel(self, channel_id: str | None = None, handle: str | None = None) -> dict:
        params = {"part": "snippet,statistics,contentDetails"}
        if channel_id:
            params["id"] = channel_id
        elif handle:
            params["forHandle"] = handle if handle.startswith("@") else f"@{handle}"
        else:
            raise UserError("channel lookup needs --id or --handle")
        items = self._get("channels", params).get("items", [])
        if not items:
            raise ApiError({"error": "NotFound", "message": f"channel not found: {channel_id or handle}"})
        it, st = items[0], items[0].get("statistics", {})
        return {
            "channel_id": it["id"], "title": it["snippet"]["title"],
            "subscribers": _int(st, "subscriberCount"), "views": _int(st, "viewCount"), "video_count": _int(st, "videoCount"),
            "uploads_playlist": it["contentDetails"]["relatedPlaylists"]["uploads"],
        }

    def uploads(self, playlist_id: str, max_items: int = 50) -> list[str]:
        ids, token = [], None
        while len(ids) < max_items:
            params = {"part": "contentDetails", "playlistId": playlist_id, "maxResults": 50}
            if token:
                params["pageToken"] = token
            body = self._get("playlistItems", params)
            ids += [it["contentDetails"]["videoId"] for it in body.get("items", [])]
            token = body.get("nextPageToken")
            if not token:
                break
        return ids[:max_items]
