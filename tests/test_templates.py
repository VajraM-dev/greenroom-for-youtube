import yaml

from greenroom import TEMPLATES

STAGE_KEYS = {"demand", "formats", "packaging", "script", "cta"}


def test_profiles_have_all_stages():
    for kind in ("educational", "blog", "music"):
        prof = yaml.safe_load((TEMPLATES / f"profile-{kind}.yaml").read_text(encoding="utf-8"))
        assert set(prof["stages"]) == STAGE_KEYS and prof["type"] == kind
        assert prof["blog_edit"] in {"suggest", "edit", "package-only"}


def test_defaults_budget():
    d = yaml.safe_load((TEMPLATES / "_defaults.yaml").read_text(encoding="utf-8"))
    assert d["api_budget"]["per_run_units"] <= d["api_budget"]["daily_cap_units"] <= 10000
    assert set(d["cache_ttl_days"]) == {"search", "videos", "channels"}


def test_gitignore_protects_secrets():
    lines = (TEMPLATES / "gitignore").read_text(encoding="utf-8").splitlines()
    assert ".env" in lines and ".cache/" in lines
