import re

import pytest

from greenroom.workspace import (
    UserError, create_item, deep_merge, dump_yaml, effective_settings, load_profile, load_yaml, slugify,
)


def test_slugify_english():
    assert slugify("Why I've Never Quite Belonged") == "why-i-ve-never-quite-belonged"


def test_slugify_devanagari_is_ascii():
    s = slugify("मी कधीच का बसलो नाही")
    assert re.fullmatch(r"[a-z0-9-]+", s) and s != "untitled"


def test_slugify_empty():
    assert slugify("!!!") == "untitled"


def test_deep_merge_nested():
    assert deep_merge({"a": {"x": 1, "y": 2}, "b": 1}, {"a": {"y": 3}}) == {"a": {"x": 1, "y": 3}, "b": 1}


def test_effective_settings_overrides_defaults(tmp_path):
    dump_yaml(tmp_path / "profiles" / "_defaults.yaml", {"api_budget": {"per_run_units": 1500, "daily_cap_units": 5000}})
    item = tmp_path / "videos" / "c" / "x"
    dump_yaml(item / "settings.yaml", {"api_budget": {"per_run_units": 300}})
    assert effective_settings(tmp_path, item)["api_budget"] == {"per_run_units": 300, "daily_cap_units": 5000}


def test_load_profile_missing(tmp_path):
    with pytest.raises(UserError):
        load_profile(tmp_path, "nope")


def test_create_item_dedupes(tmp_path):
    a = create_item(tmp_path, "video", "pramod", "Hello World", {"channel": "pramod"}, date="2026-11-26")
    b = create_item(tmp_path, "video", "pramod", "Hello World", {"channel": "pramod"}, date="2026-11-26")
    assert a.name == "2026-11-26_hello-world" and b.name == "2026-11-26_hello-world-2"
    settings = load_yaml(a / "settings.yaml")
    assert settings["title"] == "Hello World" and settings["kind"] == "video"


def test_create_item_plan_goes_to_plans(tmp_path):
    p = create_item(tmp_path, "plan", "vajratech", "AI PM course", {}, date="2026-11-26")
    assert p.parent.parent.name == "plans"
