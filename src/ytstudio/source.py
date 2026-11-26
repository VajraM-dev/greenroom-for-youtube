"""Turn a blog URL, a local Markdown file, or inline text into clean Markdown. No LLM: text stays verbatim."""
from __future__ import annotations

from pathlib import Path

import httpx


class SourceError(Exception):
    """Input could not be read; the CLI exits 2."""


def _first_heading(text: str) -> str | None:
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return None


def fetch_url(url: str, transport=None) -> dict:
    import trafilatura  # heavy (lxml stack); only URL inputs need it

    try:
        with httpx.Client(follow_redirects=True, timeout=30, headers={"User-Agent": "yt-studio/0.1"}, transport=transport) as client:
            resp = client.get(url)
    except httpx.HTTPError as exc:
        raise SourceError(f"could not fetch {url}: {exc}") from None
    if resp.status_code != 200:
        raise SourceError(f"GET {url} -> HTTP {resp.status_code}")
    markdown = trafilatura.extract(resp.text, output_format="markdown", include_comments=False,
                                   include_tables=True, favor_recall=True)
    if not markdown:
        raise SourceError(f"could not extract article text from {url}; save the post as a .md file and pass its path")
    meta = trafilatura.extract_metadata(resp.text)
    title = meta.title if meta and meta.title else url.rstrip("/").rsplit("/", 1)[-1]
    return {"title": title, "markdown": markdown, "origin": url}


def read_input(value: str, transport=None) -> dict:
    value = value.strip()
    if not value:
        raise SourceError("empty input")
    if value.startswith(("http://", "https://")):
        return fetch_url(value, transport)
    path = Path(value)
    if path.is_file():
        text = path.read_text(encoding="utf-8")
        return {"title": _first_heading(text) or path.stem, "markdown": text, "origin": str(path)}
    return {"title": value.splitlines()[0][:80], "markdown": value, "origin": "inline"}
