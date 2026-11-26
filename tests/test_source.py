import httpx
import pytest

from greenroom import source
from greenroom.source import SourceError, read_input


@pytest.fixture(autouse=True)
def public_dns(monkeypatch):
    """No network: every host resolves to a public address unless a test says otherwise."""
    names = {"internal": "127.0.0.1", "example.com": "93.184.215.14"}
    monkeypatch.setattr(source, "_addresses", lambda host: [names.get(host, host)])  # IP literals resolve to themselves

PARA = "This is a long paragraph about belonging and the quiet ways a person can feel out of place among friends. " * 4
MR = "मी निवृत्त झालो तेव्हा मला पहिल्यांदा समजले की वेळ ही सर्वात मोठी संपत्ती आहे."
HTML = (
    "<html><head><title>Why I've Never Quite Belonged</title></head><body><nav>Home Blog</nav>"
    f"<article><h1>Why I've Never Quite Belonged</h1><p>{PARA}</p><p>{MR} {PARA}</p><p>{PARA}</p></article>"
    "<footer>© site footer</footer></body></html>"
)


def transport(status=200, body=HTML):
    return httpx.MockTransport(lambda req: httpx.Response(status, html=body))


def test_url_extracts_article_and_keeps_devanagari():
    src = read_input("https://example.com/post/x", transport=transport())
    assert src["title"] == "Why I've Never Quite Belonged"
    assert MR in src["markdown"] and "site footer" not in src["markdown"]
    assert src["origin"] == "https://example.com/post/x"


def test_url_http_error():
    with pytest.raises(SourceError):
        read_input("https://example.com/post/x", transport=transport(status=404))


def test_local_markdown(tmp_path):
    p = tmp_path / "post.md"
    p.write_text("# My Post\n\nBody", encoding="utf-8")
    assert read_input(str(p))["title"] == "My Post"


def test_inline_text():
    src = read_input("Deep house mix\n01 Track A")
    assert src["title"] == "Deep house mix" and src["origin"] == "inline"


def test_empty_input():
    with pytest.raises(SourceError):
        read_input("   ")


def test_private_host_and_private_redirect_refused():
    with pytest.raises(SourceError, match="non-public"):
        read_input("http://internal/x", transport=transport())
    hop = httpx.MockTransport(lambda req: httpx.Response(302, headers={"location": "http://169.254.169.254/latest"}))
    with pytest.raises(SourceError, match="non-public"):
        read_input("https://example.com/x", transport=hop)


def test_redirect_loop_and_size_cap(monkeypatch):
    loop = httpx.MockTransport(lambda req: httpx.Response(302, headers={"location": "/again"}))
    with pytest.raises(SourceError, match="redirects"):
        read_input("https://example.com/x", transport=loop)
    monkeypatch.setattr(source, "MAX_BYTES", 100)
    with pytest.raises(SourceError, match="larger"):
        read_input("https://example.com/x", transport=transport())


def test_non_text_file_refused(tmp_path):
    p = tmp_path / "secrets.json"
    p.write_text("{}", encoding="utf-8")
    with pytest.raises(SourceError, match="only .md"):
        read_input(str(p))


def test_total_fetch_deadline(monkeypatch):
    monkeypatch.setattr(source, "TOTAL_TIMEOUT", -1)
    with pytest.raises(SourceError, match="took longer"):
        read_input("https://example.com/x", transport=transport())
