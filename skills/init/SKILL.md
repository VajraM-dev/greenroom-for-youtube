---
name: init
description: Set up greenroom in the current folder through a short guided interview - creates the private local workspace and adds a YouTube channel. Re-run any time to add another channel. Use for /greenroom:init, or when the user wants to set up greenroom or add a channel.
argument-hint: "[optional: channel handle]"
---
# greenroom: init

Arguments: `$ARGUMENTS`

CLI: `uv run --project "${CLAUDE_PLUGIN_ROOT}" greenroom <command>` from the workspace root. Never read or print `.env` or the API key. Single-quote every interpolated argument — user text, folders, channels, paths, ids, run ids, stage file names (`'<value>'`); escape a `'` inside it as `'\''`.

## Talking to the user
Follow `## Talking to the user` in `${CLAUDE_PLUGIN_ROOT}/skills/video/SKILL.md`: no commands, flags, JSON, paths, YAML or unit counts; never ask the user to type a command or edit a file (except the key setup below); one AskUserQuestion per turn, recommended first; mention "Stuck? Type /greenroom:help." once.

## Steps
1. `greenroom workspace init`, then `greenroom doctor`. Say one line: "Your greenroom workspace is ready. Everything stays on this computer in a private history; nothing is uploaded." Do not list files. The workspace repo is local; do not add a remote.
2. Ask (free text, unless given in `$ARGUMENTS`): "What's your YouTube channel handle? It looks like @name. No channel yet? Give the name you want."
   Profile name: the handle lowercased, without `@`, every run of characters outside `[a-z0-9]` turned into `-`, trimmed of `-`. If that profile already exists, say so and offer (AskUserQuestion) "Change a setting for it" · "Add a different channel".
3. AskUserQuestion "What kind of channel is it?": "Teaching a topic" (`educational`) · "Turning my blog posts into videos" (`blog`) · "Music mixes or releases" (`music`).
4. Ask (free text): "In one line: who is it for and what is it about?"
5. Language and script: infer from the handle, the niche line and the conversation (default `en` + `latin`). Only if unclear, AskUserQuestion with the likely pairs in plain words (e.g. "English" · "Marathi, Devanagari script" · "Marathi, English letters").
6. `greenroom channel add --name '<name>' --handle '<handle>' --type '<type>' --language '<lang>' --script-style '<style>' --niche '<niche>'`; add `--region '<CC>'` when the audience is clearly one country (e.g. `IN` for Marathi or Hindi); add `--no-lookup` when `youtube_api_key_set` is false. If the lookup fails, say "I couldn't find that channel on YouTube, so I set it up without linking it." and rerun with `--no-lookup`.
7. Confirm in 2 plain lines: name, kind, language, audience. If `research_default` is `light`: "Research is quick for now (general knowledge, no live YouTube data) until you add a YouTube key."
8. AskUserQuestion: "Make my first video now (Recommended)" · "Plan a series" · "Set up YouTube data (2 minutes)" (only without a key) · "Done for now".
   - First video → read `${CLAUDE_PLUGIN_ROOT}/skills/video/SKILL.md`, follow **New video**.
   - Plan → read `${CLAUDE_PLUGIN_ROOT}/skills/plan/SKILL.md` and follow it.
   - Set up YouTube data → **YouTube data setup** below.
   - Done → "Type /greenroom:video whenever you're ready."

To change a channel setting later: `greenroom channel set --name '<profile>' --key '<key>' --value '<value>'`, confirmed in one plain sentence.

## YouTube data setup
Walk through it in plain steps, one message:
1. In Google Cloud Console: create a project → enable "YouTube Data API v3" → Credentials → Create API key → restrict it to YouTube Data API v3. It is free (about 100 searches a day).
2. **Never paste the key into Claude.** Save it yourself, outside Claude:
   - Windows: open a separate terminal window (Start → "Terminal"), not this Claude Code window and not with `!`, and run `setx YOUTUBE_API_KEY "your-key"`.
   - macOS/Linux: add `export YOUTUBE_API_KEY="your-key"` to `~/.zshrc` or `~/.bashrc` in a text editor.
3. Close **every** terminal window, including this one. Open a new terminal, start Claude Code again in this folder and type /greenroom:video. (Windows only picks up the key in newly opened terminals.)
If the user pastes a key into the chat anyway: do not use or repeat it; tell them it is now in this conversation's log and to delete that key in Google Cloud and create a new one.
End with AskUserQuestion: "I'll do it now and come back" · "Skip — keep research quick".
- "I'll do it now and come back" → reply "Saved. Type /greenroom:video when you're back." and end.
- "Skip — keep research quick" → reached from the video skill's Research depth: apply `greenroom settings set --item '<folder>' --preset quick` and continue its **Run**. Reached from step 8: ask step 8's choice again.
