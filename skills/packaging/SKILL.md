---
name: packaging
description: greenroom stage rules for packaging - titles, thumbnail briefs, description and tags that make one promise and win the click against the real competing feed. Read by the greenroom packager agent.
---
# Packaging stage

> Adapted from Jake Trinder, "How I build $100k/month YouTube channels" (https://youtu.be/Ar2DXQorEm4). Wording is ours.

## Inputs
Latest `00-source`, `01-demand`, `02-formats` (whichever exist), `settings.yaml`, learnings file.

## Rules
1. Title and thumbnail make **one** promise together. The thumbnail is processed first: the right viewer must recognise the problem/outcome and that it is for them in under a second. The title then qualifies the exact problem and promise.
2. Use the formats stage's recommendation; say which format each title uses.
3. Go as broad as possible **without** losing resonance with the core viewer. Specificity costs reach — pay it only when the core viewer would otherwise not feel it is for them.
4. Expectation set here must be met by the video (raw vs polished, length, depth). Note the expectation in the brief.
5. Competitor-feed test: list 6–8 real or likely competing videos for the same search/home-feed slot and say why ours gets chosen. If it does not win, revise before writing deliverables.
6. Language: write titles, thumbnail text, description and tags in `language`, using `script_style` (`devanagari` → Devanagari only, no Latin words). Keep thumbnail text ≤ 4 words.
7. `type: music`: title = mix/release name + genre/mood + occasion; description = short intro + tracklist as chapter list (keep timestamps if the source has them) + credits; skip the competitor test beyond 3 videos.
8. Rank 5 titles; the first is the recommendation.

## Output
Analysis first, then deliverable blocks exactly as below (the export step copies them verbatim):
~~~markdown
# Packaging: <video title>
## Titles (ranked)
1. <title> — format: <pattern> — why:
...
## Thumbnail briefs
### A
### B
## Competitor-feed test
## Expectation to meet

## deliverable: title.txt
<recommended title only>
## deliverable: thumbnail-brief.md
<brief A in full, then brief B>
## deliverable: description.txt
<description; chapters as a list without timestamps unless the source has them>
## deliverable: tags.txt
<comma-separated tags>
~~~
