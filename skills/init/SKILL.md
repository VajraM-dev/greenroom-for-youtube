---
name: init
description: Set up a greenroom workspace in the current folder - create folders, defaults, .gitignore and local git, check the YouTube API key, and add channel profiles. Re-run any time to add channels. Use for /greenroom:init.
argument-hint: "[add-channel]"
---
# greenroom: init

CLI: `uv run --project "${CLAUDE_PLUGIN_ROOT}" greenroom <command>` from the workspace root. Never read or print `.env` or the API key. Single-quote every interpolated argument — user text, folders, channels, paths, ids, run ids, stage file names (`'<value>'`); escape a `'` inside it as `'\''`.

1. `greenroom workspace init`. Report what was created. The workspace repo is local; do not add a remote.
2. `greenroom doctor`. If `youtube_api_key_set` is false, explain once:
   - Create a key: Google Cloud Console → new project → enable "YouTube Data API v3" → Credentials → API key → restrict it to YouTube Data API v3.
   - Store it as a user environment variable (Windows: `setx YOUTUBE_API_KEY "<key>"`; macOS/Linux: export it in the shell profile), then restart Claude Code.
   - Light-depth stages work without a key.
3. For each channel the user wants, ask one question at a time:
   - profile name (lowercase, e.g. `vajratech`)
   - YouTube handle (`@...`)
   - type: `educational` (topic → outline), `blog` (written post → teleprompter), `music` (mixes/releases)
   - language code (`en`, `mr`, …) and script style (`latin`, `devanagari`, …)
   - niche in one sentence (who it is for, what it is about)
   Then run `greenroom channel add --name '<name>' --handle '<handle>' --type '<type>' --language '<lang>' --script-style '<style>' --niche '<niche>'`. Without a key, add `--no-lookup`.
4. Show the created profile and say the user may edit `profiles/<name>.yaml` (stage depths, `blog_edit`, `api_budget`).
5. Finish with: `/greenroom:video new <channel> <url|file|text>` and `/greenroom:plan <channel> "<idea>"`.
