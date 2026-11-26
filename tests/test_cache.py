from greenroom.cache import Cache


def make(tmp_path):
    return Cache(tmp_path, {"search": 7, "videos": 3, "channels": 30})


def test_miss_then_hit(tmp_path):
    cache = make(tmp_path)
    assert cache.get("search", {"q": "a"}) is None
    cache.put("search", {"q": "a"}, {"items": [1]}, now=1000.0)
    assert cache.get("search", {"q": "a"}, now=1000.0 + 6 * 86400) == {"items": [1]}


def test_expiry(tmp_path):
    cache = make(tmp_path)
    cache.put("videos", {"id": "x"}, {"v": 1}, now=0.0)
    assert cache.get("videos", {"id": "x"}, now=3 * 86400 + 1) is None


def test_key_ignores_param_order(tmp_path):
    cache = make(tmp_path)
    cache.put("search", {"a": 1, "b": 2}, {"ok": True})
    assert cache.get("search", {"b": 2, "a": 1}) == {"ok": True}


def test_corrupt_entry_is_a_miss(tmp_path):
    cache = make(tmp_path)
    cache.put("search", {"q": "a"}, {"ok": True})
    cache._path("search", {"q": "a"}).write_text('{"stored_at": 1', encoding="utf-8")
    assert cache.get("search", {"q": "a"}) is None


def test_locked_target_skips_write(tmp_path, monkeypatch):
    def locked(src, dst):
        raise PermissionError("in use")

    monkeypatch.setattr("greenroom.cache.os.replace", locked)
    make(tmp_path).put("search", {"q": "a"}, {"ok": True})  # must not raise
    assert not list(tmp_path.rglob("*.tmp"))
