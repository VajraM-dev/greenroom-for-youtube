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
/greenroom:init
```

### API key
Google Cloud Console → new project → enable **YouTube Data API v3** → Credentials → **API key** → restrict to YouTube Data API v3. Store it as an environment variable, never in the repo:
- Windows: `setx YOUTUBE_API_KEY "<key>"` then restart your terminal
- macOS/Linux: `export YOUTUBE_API_KEY=<key>` in your shell profile

### Permissions
The plugin runs its CLI through Bash. To skip the prompt for it, allow only that CLI, pinned to the plugin path exactly as Claude sends it (quotes included; the first permission prompt shows the exact text), in `.claude/settings.json`:
```json
{ "permissions": { "allow": ["Bash(uv run --project \"C:/Users/me/.claude/plugins/cache/greenroom/greenroom/0.1.0\" greenroom *)"] } }
```
Do **not** use a wildcard in place of the path (`--project *` can also match extra `uv` flags such as `--with`), and do **not** allow `Bash(uv run:*)` or `Bash(uv run *)`: `uv run` executes any program, so those rules approve arbitrary commands. Update the path when the plugin version changes.

A bundled hook (`hooks/hooks.json`) checks every Write/Edit: greenroom's own agents (which read untrusted blog text and YouTube titles) may write only under `.cache/`, and no one may write inside `.git/`. Other writes go through your normal permission prompts.

## Use
```
/greenroom:video new <channel> <blog-url | file.md | "topic or tracklist">
/greenroom:video run
/greenroom:video rerun packaging "titles too abstract"
/greenroom:video export
/greenroom:video published <folder> <youtube-url>
/greenroom:video review <folder> <youtube-url>
/greenroom:video status
/greenroom:plan <channel> "AI PM course" --ref <playlist-url>
```

## Settings
`profiles/<channel>.yaml` sets defaults; each video's `settings.yaml` can override:
- `stages.<stage>: off | light | full` — light never calls the API.
- `blog_edit: suggest | edit | package-only`
- `language`, `script_style` (e.g. `mr` + `devanagari`)
- `api_budget`: `per_run_units` (1500), `daily_cap_units` (5000), `max_searches` (10). When a limit is hit, the plugin pauses and asks: raise the budget or stop.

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
