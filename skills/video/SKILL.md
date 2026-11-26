---
name: video
description: Run the yt-studio video pipeline in this workspace - create a video from a blog URL, Markdown file, topic or tracklist; run demand, formats, packaging, script and CTA stages with an approval pause after each; rerun stages; export the publish package; record publishing; review results. Use for /yt-studio:video.
argument-hint: "new <channel> <url|file|text> | run [folder] | rerun <stage> [folder] <feedback> | export [folder] | published <folder> <url> | review <folder> <url> | status"
---
# yt-studio: video

Arguments: `$ARGUMENTS`

The CLI does all file, API, versioning and git work. Run it from the workspace root as:

`uv run --project "${CLAUDE_PLUGIN_ROOT}" ytstudio <command>`

Every call prints one JSON object. Exit codes: 0 ok · 2 input error (show the message, ask the user) · 3 API budget exceeded (see "Budget pause") · 4 API error (show it verbatim; never retry a 403).

Never write stage files, exports, HISTORY or INDEX yourself — always file drafts through the CLI. Never read `.env`.

Single-quote every user-supplied argument (`'<text>'`); escape a `'` inside it as `'\''`.

## Before anything
Run `ytstudio doctor`. If `initialised` is false, tell the user to run `/yt-studio:init` and stop.

## new <channel> <input>
1. `ytstudio video new --channel <channel> --input '<input>'` (add `--title '<t>'` if the user gave one; `--from-plan '<plan-folder>#ep<N>'` instead of `--input` when promoting a plan episode).
2. Show the folder, title and next stage. Continue with **run** unless the user said only "new".

## run [folder]
Default folder: the most recent `draft` row in `videos/INDEX.md` (ask if ambiguous). Loop:

1. `ytstudio video next --item <folder>` → `next.stage`, `next.depth`, `settings`.
2. If `stage` is `export`, do **export** and stop.
3. Set `draft = .cache/drafts/<folder-name>-<stage>.md` and `run_id = <folder-name>:<stage>:<YYYYMMDDHHmm>`.
4. Produce the draft:

   | Stage | Depth | How |
   |---|---|---|
   | demand, formats | light | `Agent` subagent_type `yt-studio:research-synth`, prompt: folder, stage, `depth: light`, draft path |
   | demand, formats | full | **Research fan-out** below |
   | packaging, cta | any | `Agent` subagent_type `yt-studio:packager`, prompt: folder, stage, draft path |
   | script | any | `Agent` subagent_type `yt-studio:scripter`, prompt: folder, draft path |

5. For full-depth research stages, run `ytstudio api usage --run '<run_id>' --item <folder>` and show:
   `API: <run_units> / <per_run_units> run · <daily_units> / <daily_cap_units> today · cache hits: <cache_hits>`
6. File it: `ytstudio stage file --item <folder> --stage <stage> --draft <draft> --reason '<reason>' --based-on <names the agent listed> --api-units <run_units>`. `<run_units>` is `usage.run_units` from step 5; use `0` for every other stage. Reason for a first run: `initial (<depth>)`.
7. Show the agent's summary and the filed path, then ask with AskUserQuestion: **Approve** (next stage) · **Request changes** (collect feedback → **rerun**) · **Skip this stage** · **Stop here**.
   - Skip: `ytstudio settings set --item <folder> --key stages.<stage> --value off --reason 'user skipped'`.
   - Stop: say how to resume (`/yt-studio:video run <folder>`).

### Research fan-out (full depth)
Read `max_searches` from `settings.api_budget`. Call the **Workflow** tool with
`scriptPath: "${CLAUDE_PLUGIN_ROOT}/workflows/research.js"` and
`args: {plugin_root: "${CLAUDE_PLUGIN_ROOT}", item, channel, stage, run_id, max_searches, draft_path}`.
Running this workflow is part of this command; the user opted in by invoking it.

If the Workflow tool is unavailable or the call is refused, do the same with Agents (read `${CLAUDE_PLUGIN_ROOT}/workflows/research.js` and reuse its prompts and result paths verbatim): one `yt-studio:research-synth` Agent for seed; drop keywords that are empty, over 100 characters, contain a line break, or repeat; one `yt-studio:research-synth` Agent (mode keywords) to write the list to `.cache/research/<run>/keywords.json`; then one `yt-studio:researcher` Agent per keyword, given only that file and the keyword's index (never the keyword text), all in a single message so they run in parallel; then one `yt-studio:research-synth` Agent for synthesize. Never give seed or synthesize to `yt-studio:researcher`: it has Bash, and those modes read untrusted text. Collect the same result shape.

### Budget pause
If the result has `budget_exceeded: true` (or a CLI call exits 3), stop and ask with AskUserQuestion, showing the usage line and the unresearched keywords:
- **Raise the budget** → ask for the new per-run limit; `ytstudio settings set --item <folder> --key api_budget.per_run_units --value <n> --reason 'user raised budget'`; rerun the fan-out with the same `run_id` and `keywords: <unresearched>`.
- **Use the browser** → rerun the fan-out with Agents only, adding `browser: true` to each keyword prompt (same result paths) and no CLI call.
- **Stop** → if a draft exists, file it (the draft lists unresearched keywords); otherwise leave the stage pending.
If the daily cap was the limit, say that raising per-run will not help until midnight Pacific.

## rerun <stage> [folder] <feedback>
Same as one loop iteration for that stage, adding to the agent prompt: `feedback: <text>` and `previous version: <latest stage file>`. File with `--reason 'user: <short feedback>'`. Earlier versions stay.

## export [folder]
`ytstudio export --item <folder>`. Show the export folder and file list. Remind the user: paste `title.txt`, `description.txt`, `tags.txt` into YouTube Studio; use `thumbnail-brief.md`; read `teleprompter.md`; go through `checklist.md`.

## published <folder> <url>
`ytstudio settings set --item <folder> --key youtube_url --value '<url>' --reason 'published'`. Suggest a review in ~7 days.

## review <folder> <url>
1. `ytstudio review --item <folder> --url '<url>'`.
2. Read `${CLAUDE_PLUGIN_ROOT}/skills/review/SKILL.md`. If the channel sells something, ask the user for leads/calls/customers/revenue numbers.
3. Write the review to `.cache/drafts/<folder-name>-review.md`, file it with `ytstudio stage file --stage review ...`.
4. `ytstudio learnings add --channel <channel> --item <folder-name> --text '<one-line learning>'`.

## status
`ytstudio index`, then show `videos/INDEX.md`.
