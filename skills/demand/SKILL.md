---
name: demand
description: greenroom stage rules for demand research - checks whether the target viewers already choose a video's subject on YouTube before it is made. Read by the greenroom researcher agent.
---
# Demand stage

> Adapted from Jake Trinder, "How I build $100k/month YouTube channels" (https://youtu.be/Ar2DXQorEm4). Wording is ours.

**Question:** what evidence says the people this channel wants are already choosing to watch this subject on YouTube?

## Inputs
- Latest `stages/00-source.v*.md` and `settings.yaml` in the video folder.
- `profiles/<channel>-learnings.md` if it exists (past wins and misses on this channel).

## Method
1. State the source's core lesson in one sentence.
2. Split **outcome** from **mechanism**. Outcome = what the viewer already wants (less regret, calmer mind, a job, fat loss). Mechanism = what this video brings that is new to them (a personal story, a method, an unfamiliar concept). Demand lives with the outcome; the mechanism is the differentiator. If the source only talks about the mechanism, bridge it to the outcome (pattern: "If you don't understand X, you don't understand Y").
3. Judge awareness: unaware, problem-aware, or solution-aware. Pitch at the viewer's level, not the creator's.
4. Evidence (full depth only): videos beating their own channel's median (`outlier_ratio` ≥ 3). Raw views alone are not evidence. Small-language channels (e.g. Marathi) are only judged against their own channel.
5. Negative evidence: videos on the same subject that underperformed their channel. One viral video is a clue, not proof.
6. For story-led channels, research the life problem the story solves, not the philosophical term.

## Seed keywords (full depth)
- Use the words the audience uses for the problem, not expert vocabulary.
- `language: mr` → each idea in Devanagari, romanised Marathi and English; rank them together.
- Most promising first. Never more than `max_searches`.

## Light depth
No API calls. Reason from knowledge of YouTube and the learnings file. Label every claim "judgement".

## Output (write to the draft path you were given)
~~~markdown
# Demand: <video title>
## Core lesson
## Outcome vs mechanism
## Awareness level
## Evidence
| Video | Channel | Views | × channel median | Note |
## Negative evidence
## Verdict
strong | bridge needed | weak — one paragraph: why, and the recommended angle.
~~~
