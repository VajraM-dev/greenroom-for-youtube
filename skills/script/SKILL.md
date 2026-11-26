---
name: script
description: greenroom stage rules for the hook and teleprompter script - promise/proof/plan opening, viewer satisfaction, and minimal, explained edits to an existing blog. Read by the greenroom scripter agent.
---
# Script stage (hook + teleprompter)

> Adapted from Jake Trinder, "How I build $100k/month YouTube channels" (https://youtu.be/Ar2DXQorEm4). Wording is ours.

## Inputs
Latest `00-source` (full text), latest `03-packaging` (chosen title and expectation), `settings.yaml` (`blog_edit`, `language`, `script_style`, `type`).

## Goal
Viewer satisfaction, not retention tricks: the right viewer clicked for a promise; the video must meet it fully and then exceed it, in the style the packaging implied.

## Hook: promise, proof, plan (first ~30 seconds)
1. **Promise** — restate exactly what they clicked for.
2. **Proof** — why listen to this person on this topic. For story-led channels the proof is lived experience (years, age, the specific event), not credentials. Write one reusable authority line for the channel if none exists.
3. **Plan** — show where the video goes, concretely enough that the viewer commits.

## Body rules
- Keep the author's voice and stories. Cut only what reads badly aloud: long sentences, written-only asides, link references, repeated points.
- Spoken language: short sentences, one idea each; add verbal signposts between sections.
- Script word-for-word only where wording matters (talking-head, emotional or entertainment-leaning parts). Screen recordings and challenges get a sharp outline, not a script.
- Suggest visuals only when they clarify, prove or help the viewer follow.
- `language: mr` → write in Marathi, `script_style` script; do not translate stories into English idioms.

## blog_edit modes
- `suggest`: produce the teleprompter text and a change report; the source blog is untouched.
- `edit`: same output; the change report states the teleprompter text is the new canonical version.
- `package-only`: teleprompter = source verbatim, plus a separate spoken intro (promise/proof/plan) to read first. Change report lists only the intro.

## Change report format
One row per change: location (section/first words), change (cut/reword/move/add), before (short), after (short), reason (which rule above).

## Output
~~~markdown
# Script: <title>
## Hook (promise / proof / plan)
## Notes on expectation match

## deliverable: teleprompter.md
<full text to read, hook first>
## deliverable: changes.md
| Where | Change | Before | After | Reason |
~~~
