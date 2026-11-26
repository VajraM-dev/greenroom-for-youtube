"""Turn a blog URL, a local Markdown file, or inline text into clean Markdown. No LLM: text stays verbatim."""
from __future__ import annotations

import ipaddress
import socket
import time
from pathlib import Path

import httpx

MAX_BYTES = 5 * 1024 * 1024
MAX_REDIRECTS = 5
TOTAL_TIMEOUT = 60  # seconds for the whole fetch; the per-read timeout alone allows a slow drip
TEXT_SUFFIXES = {".md", ".markdown", ".txt"}


class SourceError(Exception):
    """Input could not be read; the CLI exits 2."""


def _first_heading(text: str) -> str | None:
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return None


def _addresses(host: str) -> list[str]:
    return [info[4][0] for info in socket.getaddrinfo(host, None)]


def _check_public(url: httpx.URL) -> None:
    """Refuse non-http(s) URLs and hosts that resolve to private, loopback, link-local or reserved IPs."""
    # shortcut: httpx resolves again when connecting (DNS rebinding window); pin the IP if this ever fetches for others.
    if url.scheme not in ("http", "https") or not url.host:
        raise SourceError(f"refusing to fetch {url}")
    try:
        ips = [ipaddress.ip_address(a.split("%")[0]) for a in _addresses(url.host)]
    except (OSError, ValueError) as exc:
        raise SourceError(f"could not resolve {url.host}: {exc}") from None
    if not ips or not all(ip.is_global for ip in ips):
        raise SourceError(f"refusing to fetch {url}: host resolves to a non-public address")


def _get(url: str, transport=None) -> str:
    current = httpx.URL(url)
    deadline = time.monotonic() + TOTAL_TIMEOUT

    def check_deadline():
        if time.monotonic() > deadline:
            raise SourceError(f"{url} took longer than {TOTAL_TIMEOUT} s; save the post as a .md file")

    with httpx.Client(follow_redirects=False, timeout=30, headers={"User-Agent": "greenroom/0.1"}, transport=transport) as client:
        for _ in range(MAX_REDIRECTS + 1):
            check_deadline()
            _check_public(current)
            with client.stream("GET", current) as resp:
                if resp.is_redirect:
                    current = current.join(resp.headers["location"])
                    continue
                if resp.status_code != 200:
                    raise SourceError(f"GET {url} -> HTTP {resp.status_code}")
                body = bytearray()
                for chunk in resp.iter_bytes():
                    body += chunk
                    check_deadline()
                    if len(body) > MAX_BYTES:
                        raise SourceError(f"{url} is larger than {MAX_BYTES // (1024 * 1024)} MB; save the post as a .md file")
                return body.decode(resp.encoding or "utf-8", errors="replace")
    raise SourceError(f"{url}: more than {MAX_REDIRECTS} redirects")


def fetch_url(url: str, transport=None) -> dict:
    import trafilatura  # heavy (lxml stack); only URL inputs need it

    try:
        html = _get(url, transport)
    except httpx.HTTPError as exc:
        raise SourceError(f"could not fetch {url}: {exc}") from None
    markdown = trafilatura.extract(html, output_format="markdown", include_comments=False,
                                   include_tables=True, favor_recall=True)
    if not markdown:
        raise SourceError(f"could not extract article text from {url}; save the post as a .md file and pass its path")
    meta = trafilatura.extract_metadata(html)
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
        if path.suffix.lower() not in TEXT_SUFFIXES:
            raise SourceError(f"only .md, .markdown or .txt files can be read: {path}")
        text = path.read_text(encoding="utf-8")
        return {"title": _first_heading(text) or path.stem, "markdown": text, "origin": str(path)}
    return {"title": value.splitlines()[0][:80], "markdown": value, "origin": "inline"}
