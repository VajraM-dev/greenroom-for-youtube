export const meta = {
  name: 'research',
  description: 'yt-studio: parallel YouTube research (demand or formats) for one video, then synthesis into a stage draft',
  phases: [{ title: 'Seed' }, { title: 'Research' }, { title: 'Synthesize' }],
}

// args: { plugin_root, item, channel, stage: 'demand'|'formats', run_id, max_searches, draft_path,
//         keywords?: string[]  (set when continuing after a budget pause) }
const A = args
const CLI = `uv run --project "${A.plugin_root}" ytstudio`
const SKILL = `${A.plugin_root}/skills/${A.stage}/SKILL.md`
const RESULTS = `.cache/research/${A.run_id.replace(/[^A-Za-z0-9_-]/g, '_')}`
const quote = s => `'${String(s).replace(/'/g, `'\\''`)}'`

const RESULT_SCHEMA = {
  type: 'object',
  properties: {
    status: { type: 'string', enum: ['ok', 'budget_exceeded', 'api_error'] },
    message: { type: 'string' },
    top: { type: 'array', items: { type: 'string' } },
  },
  required: ['status'],
}

phase('Seed')
let keywords = A.keywords
if (!keywords || keywords.length === 0) {
  const seed = await agent(
    `You are the yt-studio researcher (stage ${A.stage}, mode seed). Read ${SKILL} (section "Seed keywords"), ` +
    `${A.item}/settings.yaml, the latest ${A.item}/stages/00-source.v*.md` +
    (A.stage === 'formats' ? `, the latest ${A.item}/stages/01-demand.v*.md` : '') +
    `, and profiles/${A.channel}-learnings.md if present. Return a ranked keyword list, most promising first, ` +
    `at most ${A.max_searches}. Do not call the YouTube API.`,
    { label: 'seed', phase: 'Seed', schema: { type: 'object', properties: { keywords: { type: 'array', items: { type: 'string' } } }, required: ['keywords'] } },
  )
  keywords = seed.keywords.slice(0, A.max_searches)
}

phase('Research')
const results = await parallel(keywords.map((kw, i) => () => agent(
  `You are the yt-studio researcher (mode keyword). From the workspace root run exactly:\n` +
  `mkdir -p ${RESULTS} && ${CLI} api keyword --run ${quote(A.run_id)} --item ${quote(A.item)} --q ${quote(kw)} > ${RESULTS}/${i}.json\n` +
  `Exit code 3 → delete ${RESULTS}/${i}.json and return status "budget_exceeded". Exit code 4 → read the message ` +
  `from ${RESULTS}/${i}.json, delete the file, and return status "api_error" with the message. ` +
  `Exit code 0 → read ${RESULTS}/${i}.json and return status "ok" with ` +
  `"top": the 5 strongest outliers as "title — channel — views — ×median" plus the 2 weakest. Make no other API calls.`,
  { label: `kw:${kw}`, phase: 'Research', schema: RESULT_SCHEMA },
)))

const ok = results.filter(r => r && r.status === 'ok')
const unresearched = keywords.filter((_, i) => !results[i] || results[i].status !== 'ok')
const budgetExceeded = results.some(r => r && r.status === 'budget_exceeded')
const errors = results.filter(r => r && r.status === 'api_error').map(r => r.message)

phase('Synthesize')
let summary = null
if (ok.length > 0) {
  const synth = await agent(
    `You are the yt-studio researcher (stage ${A.stage}, depth full, mode synthesize). Read ${SKILL} and follow its ` +
    `Output section. Evidence: every JSON file in ${RESULTS}/. Context: ${A.item}/settings.yaml, the latest ` +
    `${A.item}/stages/00-source.v*.md` + (A.stage === 'formats' ? ` and 01-demand.v*.md` : '') +
    `, profiles/${A.channel}-learnings.md if present. Write the stage draft to ${A.draft_path}. ` +
    (unresearched.length ? `Note in the draft that these keywords were not researched: ${unresearched.join(', ')}. ` : '') +
    `Return a summary under 150 words.`,
    { label: 'synthesize', phase: 'Synthesize', schema: { type: 'object', properties: { summary: { type: 'string' } }, required: ['summary'] } },
  )
  summary = synth.summary
}

return { draft_path: ok.length ? A.draft_path : null, summary, keywords, unresearched, budget_exceeded: budgetExceeded, errors }
