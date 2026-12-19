import { describe, expect, it } from 'vitest'
import type { CallSite, Lever } from './api'
import { countOn, envLine, filterLevers, isOverridden, leverTags, money, spendRows, totalCost, viewFromHash } from './logic'

const lever = (name: string, over: Partial<Lever> = {}): Lever => ({
  name, enabled: false, source: 'default', default: false, env_var: `CASS_FEATURE_${name.toUpperCase()}`,
  tags: [], description: '', where: '', ...over,
})

describe('levers', () => {
  const all = [
    lever('thymos', { enabled: true, source: 'profile:full', tags: ['autonomous'], description: 'Internal state ticks' }),
    lever('discord', { source: 'env:CASS_FEATURE_DISCORD', tags: ['outside'] }),
    lever('scheduler', { enabled: true, source: 'override', tags: ['autonomous', 'spends'] }),
    lever('books'),
  ]

  it('counts what is on', () => expect(countOn(all)).toBe(2))

  it('treats env vars and overrides as set by hand, not profiles or defaults', () => {
    expect(all.filter(isOverridden).map(l => l.name)).toEqual(['discord', 'scheduler'])
  })

  it('filters by search over name, description and env var, sorted by name', () => {
    expect(filterLevers(all, { search: 'ticks', tag: '', overriddenOnly: false }).map(l => l.name)).toEqual(['thymos'])
    expect(filterLevers(all, { search: 'feature_disc', tag: '', overriddenOnly: false }).map(l => l.name)).toEqual(['discord'])
    expect(filterLevers(all, { search: '  ', tag: '', overriddenOnly: false }).map(l => l.name))
      .toEqual(['books', 'discord', 'scheduler', 'thymos'])
  })

  it('filters by tag and by set-by-hand together', () => {
    expect(filterLevers(all, { search: '', tag: 'autonomous', overriddenOnly: true }).map(l => l.name)).toEqual(['scheduler'])
    expect(leverTags(all)).toEqual(['autonomous', 'outside', 'spends'])
  })

  it('names the env line that flips a lever', () => {
    expect(envLine(all[0])).toBe('CASS_FEATURE_THYMOS=0')
    expect(envLine(all[3])).toBe('CASS_FEATURE_BOOKS=1')
  })
})

describe('spend', () => {
  const usage = (calls: number, cost: number, failures = 0) => ({
    calls, input_tokens: calls * 100, output_tokens: calls * 10, cost_usd: cost,
    failures: { failures, lost: 0, rejected: 0 }, failure_rate: failures ? failures / (calls + failures) : 0,
  })
  const site = (call_site: string, u: ReturnType<typeof usage>, over: Partial<CallSite> = {}): CallSite => ({
    call_site, effective: { provider: 'anthropic', model_id: 'claude-haiku-5-5' }, override: null, pinned: false, usage: u, ...over,
  })

  it('drops idle sites, keeps failing ones, sorts by cost', () => {
    const rows = spendRows([
      site('idle', usage(0, 0)),
      site('chat', usage(10, 0.5), { pinned: true }),
      site('dream', usage(2, 1.25), { override: { provider: 'ollama', model_id: 'qwen3:14b' } }),
      site('broken', usage(0, 0, 3)),
    ], { legacy_thing: usage(1, 0.01) })
    expect(rows.map(r => r.site)).toEqual(['dream', 'chat', 'legacy_thing', 'broken'])
    expect(rows[0]).toMatchObject({ overridden: true, tokens: 220, model: 'anthropic/claude-haiku-5-5' })
    expect(rows[1].pinned).toBe(true)
    expect(rows[2]).toMatchObject({ registered: false, model: '(not a call site)' })
    expect(rows[3]).toMatchObject({ failures: 3, failureRate: 1 })
    expect(totalCost(rows)).toBeCloseTo(1.76)
  })

  it('says none for a site with no effective model', () => {
    expect(spendRows([site('x', usage(1, 0), { effective: null })], {})[0].model).toBe('none')
  })
})

describe('format and routing', () => {
  it('formats money', () => {
    expect(money(0)).toBe('$0.00')
    expect(money(0.004)).toBe('<$0.01')
    expect(money(3.456)).toBe('$3.46')
    expect(money(null)).toBe('—')
  })

  it('reads the view from the hash and falls back to levers', () => {
    expect(viewFromHash('#/spend')).toBe('spend')
    expect(viewFromHash('#users')).toBe('users')
    expect(viewFromHash('#/nope')).toBe('levers')
    expect(viewFromHash('')).toBe('levers')
  })
})

describe('rhythm', () => {
  it('orders jobs by next run, unscheduled last', async () => {
    const { taskRows } = await import('./logic')
    const t = (name: string, next_run: string | null) => ({ name, status: 'idle', last_run: null, next_run, run_count: 0 })
    expect(taskRows({ a: t('journal', null), b: t('dream', '2026-12-19T03:00:00'), c: t('rss', '2026-12-19T01:00:00') })
      .map(r => r.id)).toEqual(['c', 'b', 'a'])
    expect(taskRows(undefined)).toEqual([])
  })

  it('puts the fullest category first and carries its queue\'s paused flag', async () => {
    const { categoryRows } = await import('./logic')
    const budget = { daily_budget_usd: 5, total_spent: 1, total_remaining: 4, by_category: {
      research: { budget: 1, spent: 0.5, remaining: 0.5 }, creative: { budget: 2, spent: 1.8, remaining: 0.2 },
      none: { budget: 0, spent: 0, remaining: 0 } } }
    const rows = categoryRows(budget, { research: { paused: true } })
    expect(rows.map(r => r.category)).toEqual(['creative', 'research', 'none'])
    expect(rows[1].paused).toBe(true)
    expect(rows[2].share).toBe(0)
  })

  it('says times relative to now', async () => {
    const { relTime } = await import('./logic')
    const now = Date.parse('2026-12-19T12:00:00Z')
    expect(relTime('2026-12-19T12:05:00Z', now)).toBe('in 5 min')
    expect(relTime('2026-12-19T10:00:00Z', now)).toBe('2 h ago')
    expect(relTime('2026-12-17T12:00:00Z', now)).toBe('2 d ago')
    expect(relTime(null, now)).toBe('—')
    expect(relTime('not a date', now)).toBe('not a date')
  })
})

describe('chains', () => {
  it('orders nodes and counts the enabled ones\' tokens', async () => {
    const { chainSummary } = await import('./logic')
    const n = (id: string, order_index: number, enabled: boolean, token_estimate: number | null) =>
      ({ id, template_slug: id, order_index, enabled, locked: false, conditions: [], token_estimate })
    const s = chainSummary([n('memory', 2, true, 300), n('kernel', 0, true, 900), n('dreams', 1, false, 200), n('x', 3, true, null)])
    expect(s.ordered.map(x => x.id)).toEqual(['kernel', 'dreams', 'memory', 'x'])
    expect(s).toMatchObject({ enabled: 3, enabledTokens: 1200 })
  })

  it('says conditions in words', async () => {
    const { conditionText } = await import('./logic')
    expect(conditionText({ type: 'time_range', op: 'between', start: '22:00', end: '06:00' })).toBe('time_range 22:00–06:00')
    expect(conditionText({ type: 'phase', op: '=', phase: 'evening' })).toBe('phase = evening')
    expect(conditionText({ type: 'state', key: 'mood', op: '>', value: 0.5 })).toBe('mood > 0.5')
    expect(conditionText({ type: 'flag', op: 'is_set' })).toBe('flag is_set')
  })
})

describe('tests', () => {
  it('puts failures first, then errors and warnings', async () => {
    const { failuresFirst } = await import('./logic')
    const rows = [{ result: 'pass', test_name: 'a' }, { result: 'warning', test_name: 'b' },
      { result: 'fail', test_name: 'z' }, { result: 'error', test_name: 'c' }, { result: 'fail', test_name: 'y' }]
    expect(failuresFirst(rows).map(r => r.test_name)).toEqual(['y', 'z', 'c', 'b', 'a'])
  })

  it('gives each probe its latest score and a trend oldest-first, with no answers in sight', async () => {
    const { probeRows } = await import('./logic')
    const probes = [{ id: 'p2', name: 'Witness', category: 'witness' }, { id: 'p1', name: 'Care', category: 'compassion' }]
    const runs = [ // newest first, as /testing/probes/history returns them
      { probe_results: [{ probe_id: 'p1', score: 0.9, alignment_level: 'strong', response: 'her words' }] },
      { probe_results: [{ probe_id: 'p1', score: 0.5, alignment_level: 'moderate', response: 'her words' }] },
    ]
    const rows = probeRows(probes, runs)
    expect(rows.map(r => r.id)).toEqual(['p1', 'p2'])
    expect(rows[0]).toEqual({ id: 'p1', name: 'Care', category: 'compassion', latest: 0.9, alignment: 'strong', runs: 2, trend: [0.5, 0.9] })
    expect(rows[1].latest).toBeNull()
    expect(JSON.stringify(rows)).not.toContain('her words')
  })

  it('formats a 0-1 score as a percent', async () => {
    const { pct } = await import('./logic')
    expect(pct(0.876)).toBe('88%')
    expect(pct(null)).toBe('—')
  })
})
