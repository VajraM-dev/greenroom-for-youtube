---
name: review
description: greenroom rules for post-publish review - interpret a published video's stats against its channel, find why it worked or failed, and record a learning for future research.
---
# Review stage

> Adapted from Jake Trinder, "How I build $100k/month YouTube channels" (https://youtu.be/Ar2DXQorEm4). Wording is ours.

## Inputs
JSON from `greenroom review` (views, likes, comments, outlier_ratio, days since publish), the video's stage files, the channel learnings file.

## Rules
1. Pre-publish research is a hypothesis; the market votes. Compare against the channel median, not other channels.
2. If the channel sells something, find the funnel bottleneck: views → leads → qualified calls → customers → revenue (ask the user for numbers the API does not have). If it sells nothing, use outlier ratio, like rate and comment rate.
3. Explain *why* — topic, format, thumbnail, structure, execution — and say which causes are evidence vs guess.
4. Doubling down = keep the reason it worked and find a new or better use of the same signal; not remaking the same video.
5. Warn when a hit is off-topic: an audience that will ignore the next videos can hurt the channel.

## Output
~~~markdown
# Review: <title>
## Numbers
## Why (evidence vs guess)
## Learning (one line, reusable)
## Double-down ideas (2–3)
~~~
The one-line learning is also recorded with `greenroom learnings add`.
