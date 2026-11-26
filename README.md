# Greenroom for YouTube

A Claude Code plugin that turns a blog post, topic or tracklist into a researched, versioned YouTube publish package — titles, thumbnail briefs, a promise/proof/plan hook, a teleprompter script with explained edits, description, tags and a pre-publish checklist — and helps plan courses and series.

Not affiliated with, endorsed by, or sponsored by YouTube or Google.

Built on the framework in Jake Trinder's talk **"How I build $100k/month YouTube channels"** — https://youtu.be/Ar2DXQorEm4. All credit for the ideas goes to him; the wording and tooling here are ours.

## What it does
- **Demand** — is anyone already choosing this subject on YouTube? Outliers are judged against their own channel's median.
- **Formats** — which title/thumbnail/structure formats work for this audience, and where they fail.
- **Packaging** — 5 ranked titles, 2 thumbnail briefs, description, tags, competitor-feed test.
- **Script** — promise/proof/plan hook and a teleprompter version of your post; your original stays untouched unless you choose otherwise.
- **CTA** — optional; only the most useful next step.
- **Export** — `exports/vN/` with everything to paste into YouTube Studio.
- **Review** — post-publish stats feed a per-channel learnings file that future research reads.
- **Plan** — brainstorm a series/course, learn from a past playlist, promote episodes into the pipeline.

Each video is a folder `videos/<channel>/<date>_<slug>/` with versioned stage files, a `HISTORY.md`, and a local git commit for every change.

## Requirements
- Claude Code (works with and without Code Mode)
- [uv](https://docs.astral.sh/uv/)
- git
- A YouTube Data API v3 key for full-depth research (free: 10,000 units/day). Light depth needs no key.

## Install (per project folder)
```
mkdir my-channel && cd my-channel && claude
/plugin marketplace add VajraM-dev/greenroom-for-youtube
/plugin install greenroom@greenroom        # choose project scope
/greenroom:video
```
That's it: `/greenroom:video` sets up the folder and your channel on first use, then guides you one question at a time. Stuck at any point? Type `/greenroom:help`.

### API key
Optional — without it, research is "quick" (general knowledge, no live YouTube data). Google Cloud Console → new project → enable **YouTube Data API v3** → Credentials → **API key** → restrict to YouTube Data API v3. Store it as an environment variable, never in the repo, and **never paste it into Claude**:
- Windows: in a **separate** terminal (not inside Claude Code, not with `!`), run `setx YOUTUBE_API_KEY "<key>"`.
- macOS/Linux: add `export YOUTUBE_API_KEY="<key>"` to your shell profile in a text editor.

Then close **every** terminal window and start Claude Code from a new one — Windows only gives the key to newly opened terminals.

### Permissions
The plugin runs its CLI through Bash. To skip the prompt for it, allow only that CLI, pinned to the plugin path exactly as Claude sends it (quotes included; the first permission prompt shows the exact text), in `.claude/settings.json`:
```json
{ "permissions": { "allow": ["Bash(uv run --project \"C:/Users/me/.claude/plugins/cache/greenroom/greenroom/0.1.0\" greenroom *)"] } }
```
Do **not** use a wildcard in place of the path (`--project *` can also match extra `uv` flags such as `--with`), and do **not** allow `Bash(uv run:*)` or `Bash(uv run *)`: `uv run` executes any program, so those rules approve arbitrary commands. Update the path when the plugin version changes.

A bundled hook (`hooks/hooks.json`) checks every Write/Edit: greenroom's own agents (which read untrusted blog text and YouTube titles) may write only under `.cache/`, and no one may write inside `.git/`. Other writes go through your normal permission prompts.

## Use
Type `/greenroom:video`. It picks up where you left off, or asks whether to start a new video, continue one, or plan a series. Each step shows a short summary and asks one question: continue, change something, or stop for now.

Research depth is asked once per video: **Quick** (no YouTube data), **Small real check** (about 2 searches — good for a first test) or **Full**.

`/greenroom:help [question]` says where you are and what to do next.

### Shortcuts
```
/greenroom:video <blog-url | file.md | "topic or tracklist">
/greenroom:video rerun packaging "titles too abstract"
/greenroom:video export
/greenroom:plan "AI PM course" <playlist-url>
/greenroom:init                                   # add another channel
```

## Settings
Just tell Claude what to change ("always write in Marathi", "skip the CTA"). Under the hood, `profiles/<channel>.yaml` sets defaults and each video's `settings.yaml` can override:
- `stages.<stage>: off | light | full` — light never calls the API.
- `blog_edit: suggest | edit | package-only`
- `language`, `script_style` (e.g. `mr` + `devanagari`)
- `api_budget`: `per_run_units` (1500), `daily_cap_units` (5000), `max_searches` (10). When a limit is hit, the plugin pauses and asks: use what it found, allow a bit more, or stop.

## Known limits
- Outlier baselines use the median of a channel's last 50 uploads, mixing Shorts and long-form.
- Blog extraction works on server-rendered pages; for others, save the post as `.md`.
- Chapter timestamps are filled in by you after the edit.
- The URL fetch checks DNS once before connecting, so a DNS-rebinding window remains. Only paste URLs you trust.

## Development
```
uv sync
uv run pytest -q
claude --plugin-dir /path/to/greenroom      # in a test workspace
```

## License
MIT
