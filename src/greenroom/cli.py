"""greenroom CLI. Every command prints one JSON object.
Exit codes: 0 ok, 1 unexpected error, 2 user/input error, 3 API budget exceeded, 4 API error."""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path, PurePath, PureWindowsPath

import pendulum

from . import TEMPLATES
from .budget import BudgetExceeded, Ledger
from .cache import Cache
from .export import export_item
from .guard import hook_output
from .outliers import channel_outliers, keyword_research, playlist_report, ratio
from .source import SourceError, read_input
from .versioning import (STAGE_PREFIX, export_stale, file_stage, git_commit, iter_items, latest, next_stage,
                         norm_stamp, now_stamp, record, split_front_matter, stale_stages, status_of,
                         write_index)
from .workspace import (UserError, create_item, dump_yaml, effective_settings, load_profile, load_yaml,
                        profile_path)
from .youtube import ApiError, YouTube

PROFILE_KEYS = ("channel_id", "handle", "type", "language", "script_style", "region", "niche",
                "stages", "blog_edit", "api_budget")


# ---------- helpers ----------

def is_anchored(value: str) -> bool:
    # Checked before .resolve(): resolving a UNC path (\\host\share) makes Windows contact that host over SMB.
    return bool(PureWindowsPath(value).drive or PurePath(value).root or PureWindowsPath(value).root)


def item_dir(ws: Path, value: str) -> Path:
    if is_anchored(value):
        raise UserError(f"not a video/plan folder: {value}")
    d = (ws / value).resolve()
    if not d.is_relative_to(ws.resolve()) or not (d / "settings.yaml").exists():
        raise UserError(f"not a video/plan folder: {value}")
    return d


def check_name(value: str, flag: str) -> str:
    if not re.fullmatch(r"[a-z0-9-]+", value):
        raise UserError(f"{flag} must use lowercase letters, digits and hyphens")
    if re.fullmatch(r"con|prn|aux|nul|com[1-9]|lpt[1-9]", value):
        raise UserError(f"{flag} cannot be a Windows reserved name: {value}")
    return value


def check_ids(values: list[str], flag: str) -> list[str]:
    ids = [i for v in values for i in v.split(",")]  # "a,b" and "a b" both work
    for i in ids:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", i):
            raise UserError(f"{flag} values must use letters, digits, '_' and '-': {i}")
    return ids


def video_id(url: str) -> str:
    m = re.search(r"(?:youtu\.be/|[?&]v=|/shorts/|/live/)([A-Za-z0-9_-]{11})", url)
    if not m:
        raise UserError(f"cannot find a video id in {url}")
    return m.group(1)


def extract_episode(body: str, n: int) -> str:
    m = re.search(rf"^### Episode {n}\b.*$", body, re.M)
    if not m:
        raise UserError(f"Episode {n} not found (plan headings must be '### Episode N: Title')")
    rest = body[m.end():]
    stop = re.search(r"^#{2,3} ", rest, re.M)
    return (m.group(0)[4:] + "\n" + (rest[:stop.start()] if stop else rest)).strip() + "\n"


def settings_for(ws: Path, item: Path | None) -> dict:
    s = effective_settings(ws, item) if item else load_yaml(ws / "profiles" / "_defaults.yaml")
    if "api_budget" not in s or "cache_ttl_days" not in s:
        raise UserError("profiles/_defaults.yaml is missing; run `greenroom workspace init`")
    return s


def ledger_for(ws: Path, s: dict) -> Ledger:
    return Ledger(ws / ".cache" / "quota.json", s["api_budget"])


def youtube_for(ws: Path, run: str, s: dict) -> YouTube:
    return YouTube(ledger_for(ws, s), Cache(ws / ".cache" / "api", s["cache_ttl_days"]), run)


def set_dotted(data: dict, dotted: str, value: str) -> tuple:
    """Set data[a][b]... from a dotted key; returns (old, new)."""
    if not re.fullmatch(r"[a-z_]+(\.[a-z_]+)*", dotted):
        raise UserError(f"setting names use lowercase letters and '_', dot-separated: {dotted}")
    node, keys = data, dotted.split(".")
    for key in keys[:-1]:
        node = node.setdefault(key, {})
        if not isinstance(node, dict):
            raise UserError(f"{key} is a single value, not a group of settings: {dotted}")
    # Not YAML: `no`/`on`/dates would turn into bools/dates. Numbers stay numbers; `off` stays the string "off".
    old, new = node.get(keys[-1]), value
    for cast in (int, float):
        try:
            new = cast(value)
            if not math.isfinite(new):
                raise UserError(f"not a usable number: {value}")
            break
        except ValueError:
            pass
    node[keys[-1]] = new
    return old, new


def profile_names(ws: Path) -> list[str]:
    return sorted(p.stem for p in (ws / "profiles").glob("*.yaml") if not p.stem.startswith("_"))


def key_set() -> bool:
    return bool(os.environ.get("YOUTUBE_API_KEY"))  # never print the value


PRESETS = {
    "quick": {"stages.demand": "light", "stages.formats": "light"},
    "small": {"stages.demand": "full", "stages.formats": "full", "api_budget.per_run_units": "300",
              "api_budget.max_searches": "2", "api_budget.max_channels_per_keyword": "3"},
    "full": {"stages.demand": "full", "stages.formats": "full"},
}


def with_usage(yt: YouTube, data) -> dict:
    return {"data": data, "usage": {**yt.ledger.status(yt.run_id), "units_this_call": yt.units,
                                    "cache_hits_this_call": yt.cache_hits}}


# ---------- commands ----------

def cmd_doctor(ws, a):
    return {
        "workspace": str(ws),
        "initialised": (ws / "profiles" / "_defaults.yaml").exists(),
        "git": shutil.which("git") is not None,
        "youtube_api_key_set": key_set(),
        "profiles": profile_names(ws),
    }


def item_updated(item: Path) -> str:
    history = item / "HISTORY.md"
    lines = history.read_text(encoding="utf-8").splitlines() if history.exists() else []
    stamp = lines[2][2:].split(" · ")[0] if len(lines) > 2 and lines[2].startswith("- ") else ""
    return stamp or item.name[:10]  # folder names start with the creation date


def published_at(item: Path) -> str | None:
    """Stamp of the newest HISTORY entry that recorded the YouTube link."""
    history = item / "HISTORY.md"
    for line in history.read_text(encoding="utf-8").splitlines() if history.exists() else []:
        if line.startswith("- ") and (" · published at " in line or " · settings youtube_url: " in line):
            return line[2:].split(" · ")[0]
    return None


def item_next(ws: Path, item: Path, s: dict) -> str | None:
    if s.get("kind") == "plan":
        return None if latest(item, "plan") else "plan"
    stage = next_stage(item, effective_settings(ws, item))["stage"]
    return None if stage == "export" else stage


def suggest(ws: Path, items: list[dict], stale_export: set[str]) -> dict:
    def pick(action, test, reason):
        for it in items:  # newest first
            if test(it):
                return {"action": action, "folder": it["folder"], "reason": reason.format(**it)}
        return None

    if not (ws / "profiles" / "_defaults.yaml").exists():
        return {"action": "init", "folder": None, "reason": "This folder is not set up yet."}
    if not profile_names(ws):
        return {"action": "add_channel", "folder": None, "reason": "Add a channel before making videos."}
    def review_due(it):
        stamp = it.get("published_at")
        return bool(stamp) and pendulum.parse(norm_stamp(stamp), tz=pendulum.local_timezone()).diff(
            pendulum.now()).in_days() >= 6

    waiting = pick("new_video", lambda it: it["status"] == "published",
                   '"{title}" is published; check back in about a week to review it.')
    return (pick("continue", lambda it: it["kind"] == "video" and it["next_stage"]
                 and it["status"] in ("draft", "exported"), "'{title}' is waiting on the {next_stage} stage.")
            or pick("export", lambda it: it["kind"] == "video" and not it["next_stage"] and (
                it["status"] == "draft" or (it["status"] == "exported" and it["folder"] in stale_export)),
                    "'{title}' has every stage done and needs a fresh export.")
            or pick("publish", lambda it: it["status"] == "exported", "'{title}' is exported and ready to publish.")
            or pick("review", lambda it: it["status"] == "published" and review_due(it),
                    "'{title}' is published and not reviewed yet.")
            or (waiting and {**waiting, "folder": None})
            or {"action": "new_video", "folder": None, "reason": "Nothing is in progress."})


def cmd_status(ws, a):
    items, stale_export = [], set()
    for item, s in iter_items(ws):
        folder = item.relative_to(ws).as_posix()
        if export_stale(item):
            stale_export.add(folder)
        items.append({"folder": folder, "title": s.get("title", ""), "channel": item.parent.name,
                      "kind": s.get("kind", "video"), "status": status_of(item, s),
                      "next_stage": item_next(ws, item, s), "stale": stale_stages(item, effective_settings(ws, item)),
                      "updated": item_updated(item), "published_at": published_at(item)})
    items.sort(key=lambda it: norm_stamp(it["updated"]), reverse=True)
    return {"initialised": (ws / "profiles" / "_defaults.yaml").exists(), "api_key_set": key_set(),
            "profiles": profile_names(ws), "items": items, "suggested": suggest(ws, items, stale_export)}


def cmd_workspace_init(ws, a):
    created = []
    for sub in ("profiles", "videos", "plans"):
        (ws / sub).mkdir(exist_ok=True)
    defaults = ws / "profiles" / "_defaults.yaml"
    if not defaults.exists():
        shutil.copy(TEMPLATES / "_defaults.yaml", defaults)
        created.append("profiles/_defaults.yaml")
    gitignore = ws / ".gitignore"
    have = set(gitignore.read_text(encoding="utf-8").splitlines()) if gitignore.exists() else set()
    missing = [l for l in (TEMPLATES / "gitignore").read_text(encoding="utf-8").splitlines() if l and l not in have]
    if missing:
        with gitignore.open("a", encoding="utf-8") as f:
            f.write(("\n" if have else "") + "\n".join(missing) + "\n")
        created.append(".gitignore")
    if not (ws / ".git").exists():
        try:
            subprocess.run(["git", "init", "-q", str(ws)], check=True, capture_output=True)
        except (OSError, subprocess.CalledProcessError) as exc:
            raise UserError(f"git init failed ({exc}); install git and rerun `greenroom workspace init`") from None
        created.append(".git")
    index = write_index(ws)
    return {"workspace": str(ws), "created": created,
            "git_warning": git_commit(ws, [defaults, gitignore, index], "workspace: init")}


def cmd_channel_add(ws, a):
    check_name(a.name, "--name")
    path = profile_path(ws, a.name)
    if path.exists() and not a.force:
        raise UserError(f"profile exists: {path} (use --force to replace)")
    prof = load_yaml(TEMPLATES / f"profile-{a.type}.yaml")
    prof.update({"handle": a.handle, "language": a.language, "script_style": a.script_style, "niche": a.niche})
    if a.region:
        prof["region"] = a.region
    research = "full" if key_set() else "light"  # light research needs no API key
    for stage in ("demand", "formats"):
        if prof["stages"].get(stage) != "off":  # music turns research off; keep that
            prof["stages"][stage] = research
    if a.no_lookup:
        prof["channel_id"] = a.channel_id
    else:
        yt = youtube_for(ws, "channel-add", settings_for(ws, None))
        ch = yt.channel(handle=a.handle)
        prof["channel_id"], prof["channel_title"] = ch["channel_id"], ch["title"]
    dump_yaml(path, prof)
    learnings = ws / "profiles" / f"{a.name}-learnings.md"
    if not learnings.exists():
        learnings.write_text(f"# Learnings: {a.name}\n\nPost-publish findings, newest first. Research stages read this file.\n\n",
                             encoding="utf-8")
    return {"profile": path.relative_to(ws).as_posix(), **prof, "research_default": research,
            "git_warning": git_commit(ws, [path, learnings], f"profiles: add {a.name}")}


def cmd_channel_set(ws, a):
    load_profile(ws, check_name(a.name, "--name"))
    if a.key in ("channel_id", "handle"):
        raise UserError(f"{a.key} is set by the channel lookup; add the channel again to change it")
    path = profile_path(ws, a.name)
    prof = load_yaml(path)
    _, new = set_dotted(prof, a.key, a.value)
    dump_yaml(path, prof)
    return {"profile": a.name, "key": a.key, "value": new,
            "git_warning": git_commit(ws, [path], f"profiles: set {a.name} {a.key}")}


def cmd_video_new(ws, a):
    prof = load_profile(ws, check_name(a.channel, "--channel"))
    settings = {k: prof[k] for k in PROFILE_KEYS if k in prof}
    settings["channel"] = a.channel
    if a.from_plan:
        plan_ref, _, ep = a.from_plan.partition("#ep")
        plan = item_dir(ws, plan_ref)
        plan_file = latest(plan, "plan")
        if not plan_file or not ep.isdigit():
            raise UserError("--from-plan needs <plan-folder>#ep<N> and a filed plan version")
        _, body = split_front_matter(plan_file.read_text(encoding="utf-8"))
        section = extract_episode(body, int(ep))
        src = {"title": section.splitlines()[0].split(":", 1)[-1].strip(), "markdown": section,
               "origin": f"{plan_file.relative_to(ws).as_posix()}#ep{ep}"}
    elif a.input:
        src = read_input(a.input)
    else:
        raise UserError("pass --input <url|file|text> or --from-plan <plan-folder>#ep<N>")
    settings["input"] = src["origin"]
    title = a.title or src["title"]
    d = create_item(ws, "video", a.channel, title, settings)
    filed = file_stage(ws, d, "source", f"> Source: {src['origin']}\n\n{src['markdown']}", [], "ingest", 0,
                       extra_paths=(d / "settings.yaml",))
    return {"item": d.relative_to(ws).as_posix(), "title": title, "source": filed,
            "next": next_stage(d, effective_settings(ws, d))}


def cmd_video_next(ws, a):
    d = item_dir(ws, a.item)
    s = effective_settings(ws, d)
    return {"item": d.relative_to(ws).as_posix(), "next": next_stage(d, s), "stale": stale_stages(d, s), "settings": s}


def cmd_stage_file(ws, a):
    d = item_dir(ws, a.item)
    for name in a.based_on:
        if not re.fullmatch(r"\d\d-[a-z]+\.v\d+\.md", name):
            raise UserError(f"--based-on must be stage file names like 01-demand.v1.md: {name}")
    draft = cache_path(ws, a.draft, "--draft", ".cache/drafts")
    if not draft.is_file():
        raise UserError(f"draft not found: {a.draft}")
    return file_stage(ws, d, a.stage, draft.read_text(encoding="utf-8"), a.based_on, a.reason, a.api_units)


def cmd_settings_set(ws, a):
    d = item_dir(ws, a.item)
    path = d / "settings.yaml"
    s = load_yaml(path)
    if a.preset:
        if a.key is not None or a.value is not None:
            raise UserError("--preset cannot be combined with --key/--value")
        prof = load_yaml(profile_path(ws, s.get("channel", "")))
        for key, value in PRESETS[a.preset].items():
            if not (key.startswith("stages.") and prof.get("stages", {}).get(key[7:]) == "off"):  # channel keeps it off
                set_dotted(s, key, value)
        if a.preset == "full":  # undo a `small` preset: back to the channel's budget, else the defaults
            if "api_budget" in prof:
                s["api_budget"] = prof["api_budget"]
            else:
                s.pop("api_budget", None)
        dump_yaml(path, s)
        warning = record(ws, d, f"preset {a.preset}" + (f" · {a.reason}" if a.reason else ""), [path],
                         f"{d.parent.name}/{d.name}: preset {a.preset}")
        eff = effective_settings(ws, d)
        return {"item": d.relative_to(ws).as_posix(), "preset": a.preset,
                "settings": {"stages": eff.get("stages", {}), "api_budget": eff.get("api_budget", {})},
                "needs_api_key": a.preset != "quick" and not key_set(), "git_warning": warning}
    if a.key is None or a.value is None or a.reason is None:
        raise UserError("settings set needs --key, --value and --reason (or --preset)")
    old, new = set_dotted(s, a.key, a.value)
    dump_yaml(path, s)
    warning = record(ws, d, f"settings {a.key}: {old} -> {new} · {a.reason}", [path],
                     f"{d.parent.name}/{d.name}: set {a.key}")
    return {"key": a.key, "old": old, "new": new, "git_warning": warning}


def cmd_export(ws, a):
    d = item_dir(ws, a.item)
    return {**export_item(ws, d), "stale": stale_stages(d, effective_settings(ws, d))}


def cmd_plan_new(ws, a):
    prof = load_profile(ws, check_name(a.channel, "--channel"))
    settings = {k: prof[k] for k in PROFILE_KEYS if k in prof}
    settings.update({"channel": a.channel, "idea": a.idea})
    d = create_item(ws, "plan", a.channel, a.idea, settings)
    warning = record(ws, d, "plan created", [d / "settings.yaml"], f"{a.channel}/{d.name}: plan created")
    return {"item": d.relative_to(ws).as_posix(), "git_warning": warning}


def cmd_index(ws, a):
    return {"index": write_index(ws).relative_to(ws).as_posix()}


def cmd_review(ws, a):
    d = item_dir(ws, a.item)
    s = settings_for(ws, d)
    yt = youtube_for(ws, f"review:{d.name}", s)
    stats = yt.videos([video_id(a.url)])
    if not stats:
        raise UserError(f"video not found or private: {a.url}")
    v = stats[0]
    base = channel_outliers(yt, s["channel_id"])["baseline_median_views"] if s.get("channel_id") else 0
    if s.get("youtube_url") != a.url:
        raw = load_yaml(d / "settings.yaml")
        raw["youtube_url"] = a.url
        dump_yaml(d / "settings.yaml", raw)
        record(ws, d, f"published at {a.url}", [d / "settings.yaml"], f"{d.parent.name}/{d.name}: published")
    days = pendulum.parse(v["published_at"]).diff(pendulum.now()).in_days() if v.get("published_at") else None
    return with_usage(yt, {
        "video": v, "days_since_publish": days, "channel_baseline_median_views": base,
        "outlier_ratio": ratio(v["views"], base),
        "like_rate": round(v["likes"] / v["views"], 4) if v["views"] else None,
        "comment_rate": round(v["comments"] / v["views"], 4) if v["views"] else None,
    })


def cmd_learnings_add(ws, a):
    path = ws / "profiles" / f"{check_name(a.channel, '--channel')}-learnings.md"
    if not path.exists():
        raise UserError(f"no learnings file for {a.channel}; run `greenroom channel add` first")
    lines = path.read_text(encoding="utf-8").splitlines()
    lines.insert(min(4, len(lines)), f"- {now_stamp()[:10]} · {a.item} · {a.text}")  # newest first, under the intro
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"learnings": path.relative_to(ws).as_posix(),
            "git_warning": git_commit(ws, [path], f"profiles: learning for {a.channel}")}


def cache_path(ws, value, flag, folder, suffix=None):
    path = None if is_anchored(value) else (ws / value).resolve()
    if path is None or not path.is_relative_to((ws / folder).resolve()) or (suffix and path.suffix != suffix):
        raise UserError(f"{flag} must be a relative path inside {folder}/" + (f" ending in {suffix}" if suffix else "")
                        + f": {value}")
    return path


def keyword_from_file(ws, value, index):
    # The research agent has Bash; it passes a path and index so it never sees the (untrusted) keyword text.
    if index is None:
        raise UserError("--q-file needs --index")
    try:
        keywords = json.loads(cache_path(ws, value, "--q-file", ".cache/research", ".json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise UserError(f"cannot read --q-file {value}: {exc}") from None
    if not isinstance(keywords, list) or not 0 <= index < len(keywords):
        raise UserError(f"--index {index} out of range for {value}")
    kw = keywords[index]
    if not isinstance(kw, str) or not 0 < len(kw) <= 100 or "\n" in kw or "\r" in kw:
        raise UserError(f"keyword {index} in {value} must be one line of 1-100 characters")
    return kw


def cmd_api(ws, a):
    s = settings_for(ws, item_dir(ws, a.item) if a.item else None)
    if a.api_cmd == "usage":
        return {"data": None, "usage": ledger_for(ws, s).status(a.run)}
    if getattr(a, "id", None):
        check_ids([a.id], "--id")
    yt = youtube_for(ws, a.run, s)
    language = getattr(a, "language", None) or s.get("language")
    region = getattr(a, "region", None) or s.get("region")
    if a.api_cmd == "keyword":
        max_channels = a.max_channels or s["api_budget"].get("max_channels_per_keyword", 5)
        data = keyword_research(yt, a.q if a.q is not None else keyword_from_file(ws, a.q_file, a.index), language=language, region=region, max_channels=max_channels)
    elif a.api_cmd == "search":
        data = yt.search(a.q, language=language, region=region)
    elif a.api_cmd == "videos":
        data = yt.videos(check_ids(a.ids, "--ids"))
    elif a.api_cmd == "channel":
        data = yt.channel(channel_id=a.id, handle=a.handle)
    elif a.api_cmd == "channel-outliers":
        data = channel_outliers(yt, a.id)
    else:  # playlist
        data = playlist_report(yt, a.id)
    out = with_usage(yt, data)
    if getattr(a, "out", None):
        # The research agent has Bash; it gets only this summary, never the untrusted titles in the file.
        path = cache_path(ws, a.out, "--out", ".cache/research", ".json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        videos = data["videos"] if isinstance(data, dict) else data
        return {"out": a.out, "videos": len(videos), "usage": out["usage"]}
    return out


def cmd_guard_write(ws, a):
    """PreToolUse hook for Write|Edit (the console entry point short-cuts this; see guard.main)."""
    return hook_output(sys.stdin.buffer.read())


# ---------- parser ----------

class JsonArgumentParser(argparse.ArgumentParser):
    def error(self, message):  # subparsers inherit this class, so every usage error becomes JSON, exit 2
        raise UserError(f"{self.prog}: {message}")


def build_parser() -> argparse.ArgumentParser:
    p = JsonArgumentParser(prog="greenroom")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("doctor").set_defaults(func=cmd_doctor)
    sub.add_parser("index").set_defaults(func=cmd_index)
    sub.add_parser("status").set_defaults(func=cmd_status)
    sub.add_parser("guard-write").set_defaults(func=cmd_guard_write)  # plugin hook, not for users

    w = sub.add_parser("workspace").add_subparsers(dest="sub", required=True)
    w.add_parser("init").set_defaults(func=cmd_workspace_init)

    c = sub.add_parser("channel").add_subparsers(dest="sub", required=True)
    s = c.add_parser("add")
    s.add_argument("--name", required=True)
    s.add_argument("--handle", required=True)
    s.add_argument("--type", required=True, choices=["educational", "blog", "music"])
    s.add_argument("--language", default="en")
    s.add_argument("--script-style", default="latin")
    s.add_argument("--niche", required=True)
    s.add_argument("--region")
    s.add_argument("--channel-id")
    s.add_argument("--no-lookup", action="store_true")
    s.add_argument("--force", action="store_true")
    s.set_defaults(func=cmd_channel_add)
    s = c.add_parser("set")
    s.add_argument("--name", required=True)
    s.add_argument("--key", required=True)
    s.add_argument("--value", required=True)
    s.set_defaults(func=cmd_channel_set)

    v = sub.add_parser("video").add_subparsers(dest="sub", required=True)
    s = v.add_parser("new")
    s.add_argument("--channel", required=True)
    s.add_argument("--input")
    s.add_argument("--title")
    s.add_argument("--from-plan")
    s.set_defaults(func=cmd_video_new)
    s = v.add_parser("next")
    s.add_argument("--item", required=True)
    s.set_defaults(func=cmd_video_next)

    st = sub.add_parser("stage").add_subparsers(dest="sub", required=True)
    s = st.add_parser("file")
    s.add_argument("--item", required=True)
    s.add_argument("--stage", required=True, choices=sorted(STAGE_PREFIX))
    s.add_argument("--draft", required=True)
    s.add_argument("--reason", required=True)
    s.add_argument("--based-on", nargs="*", default=[])
    s.add_argument("--api-units", type=int, default=0)
    s.set_defaults(func=cmd_stage_file)

    se = sub.add_parser("settings").add_subparsers(dest="sub", required=True)
    s = se.add_parser("set")
    s.add_argument("--item", required=True)
    s.add_argument("--key")
    s.add_argument("--value")
    s.add_argument("--reason")  # required with --key/--value; checked in cmd_settings_set
    s.add_argument("--preset", choices=sorted(PRESETS))
    s.set_defaults(func=cmd_settings_set)

    s = sub.add_parser("export")
    s.add_argument("--item", required=True)
    s.set_defaults(func=cmd_export)

    pl = sub.add_parser("plan").add_subparsers(dest="sub", required=True)
    s = pl.add_parser("new")
    s.add_argument("--channel", required=True)
    s.add_argument("--idea", required=True)
    s.set_defaults(func=cmd_plan_new)

    s = sub.add_parser("review")
    s.add_argument("--item", required=True)
    s.add_argument("--url", required=True)
    s.set_defaults(func=cmd_review)

    lr = sub.add_parser("learnings").add_subparsers(dest="sub", required=True)
    s = lr.add_parser("add")
    s.add_argument("--channel", required=True)
    s.add_argument("--item", required=True)
    s.add_argument("--text", required=True)
    s.set_defaults(func=cmd_learnings_add)

    api = sub.add_parser("api").add_subparsers(dest="api_cmd", required=True)
    for name in ("usage", "search", "keyword", "videos", "channel", "channel-outliers", "playlist"):
        s = api.add_parser(name)
        s.add_argument("--run", required=True)
        s.add_argument("--item")
        s.set_defaults(func=cmd_api)
        if name == "search":
            s.add_argument("--q", required=True)
        if name == "keyword":
            q = s.add_mutually_exclusive_group(required=True)
            q.add_argument("--q")
            q.add_argument("--q-file", help="JSON list of keywords inside .cache/research/; use with --index")
            s.add_argument("--index", type=int)
        if name in ("search", "keyword"):
            s.add_argument("--language")
            s.add_argument("--region")
        if name == "keyword":
            s.add_argument("--max-channels", type=int)
        if name in ("keyword", "videos", "playlist"):
            s.add_argument("--out", help="write the full result here; print only a summary")
        if name == "videos":
            s.add_argument("--ids", nargs="+", required=True, help="video ids, space- or comma-separated")
        if name == "channel":
            s.add_argument("--id")
            s.add_argument("--handle")
        if name in ("channel-outliers", "playlist"):
            s.add_argument("--id", required=True)
    return p


def emit(obj, code: int) -> int:
    print(json.dumps(obj, ensure_ascii=False, indent=2))
    return code


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Devanagari on Windows consoles
    ws = Path.cwd()
    try:
        args = build_parser().parse_args(argv)
        return emit(args.func(ws, args), 0)
    except (UserError, SourceError) as exc:
        return emit({"error": "UserError", "message": str(exc)}, 2)
    except BudgetExceeded as exc:
        return emit(exc.detail, 3)
    except ApiError as exc:
        return emit(exc.detail, 4)
    except Exception as exc:  # still one JSON object, never a traceback
        return emit({"error": type(exc).__name__, "message": str(exc)}, 1)
