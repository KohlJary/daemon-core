// What the views compute from the routes' answers, kept apart from React so it's tested.
import type { Budget, CallSite, ChainNode, Lever, SystemTask, Usage } from './api'

export type LeverFilter = { search: string; tag: string; overriddenOnly: boolean }

/** A lever is "overridden" when someone set it by hand: an env var or an in-process override.
 *  Sources from features.resolve(): "default", "profile:<name>", "env:<VAR>", "override". */
export const isOverridden = (l: Lever) => l.source.startsWith('env:') || l.source === 'override'

export function filterLevers(levers: Lever[], f: LeverFilter): Lever[] {
  const q = f.search.trim().toLowerCase()
  return levers
    .filter(l => !q || l.name.toLowerCase().includes(q) || l.description.toLowerCase().includes(q)
      || l.env_var.toLowerCase().includes(q))
    .filter(l => !f.tag || l.tags.includes(f.tag))
    .filter(l => !f.overriddenOnly || isOverridden(l))
    .sort((a, b) => a.name.localeCompare(b.name))
}

export function leverTags(levers: Lever[]): string[] {
  return [...new Set(levers.flatMap(l => l.tags))].sort()
}

export function countOn(levers: Lever[]): number {
  return levers.filter(l => l.enabled).length
}

/** The env line an operator would set to flip a lever (the tool never writes it). */
export function envLine(l: Lever): string {
  return `${l.env_var}=${l.enabled ? 0 : 1}`
}

export function money(n: number | null | undefined): string {
  if (n == null || Number.isNaN(n)) return '—'
  if (n > 0 && n < 0.01) return '<$0.01'
  return `$${n.toFixed(2)}`
}

export type SpendRow = { site: string; model: string; calls: number; tokens: number; cost: number;
  failures: number; failureRate: number; pinned: boolean; overridden: boolean; registered: boolean }

/** One row per call site that spent or failed, plus unregistered sites from the ledger, most
 *  expensive first. Sites that did nothing in the window are left out. */
export function spendRows(sites: CallSite[], other: Record<string, Usage>): SpendRow[] {
  const row = (site: string, u: Usage, extra: Partial<SpendRow>): SpendRow => ({
    site, model: '', calls: u.calls, tokens: u.input_tokens + u.output_tokens, cost: u.cost_usd,
    failures: u.failures?.failures ?? 0, failureRate: u.failure_rate ?? 0,
    pinned: false, overridden: false, registered: true, ...extra,
  })
  const rows = [
    ...sites.map(s => row(s.call_site, s.usage, {
      model: s.effective ? `${s.effective.provider}/${s.effective.model_id}` : 'none',
      pinned: s.pinned, overridden: !!s.override,
    })),
    ...Object.entries(other).map(([name, u]) => row(name, u, { model: '(not a call site)', registered: false })),
  ]
  return rows.filter(r => r.calls > 0 || r.failures > 0)
    .sort((a, b) => b.cost - a.cost || b.calls - a.calls || a.site.localeCompare(b.site))
}

export function totalCost(rows: SpendRow[]): number {
  return rows.reduce((sum, r) => sum + r.cost, 0)
}

export const VIEWS = ['levers', 'rhythm', 'chains', 'tests', 'retrieval', 'spend', 'users'] as const
export type View = typeof VIEWS[number]

export function viewFromHash(hash: string): View {
  const v = hash.replace(/^#\/?/, '') as View
  return (VIEWS as readonly string[]).includes(v) ? v : 'levers'
}

// Rhythm

export type TaskRow = SystemTask & { id: string }

/** System jobs, soonest next run first; jobs with no next run go last, by name. */
export function taskRows(tasks: Record<string, SystemTask> | undefined): TaskRow[] {
  return Object.entries(tasks ?? {}).map(([id, t]) => ({ id, ...t }))
    .sort((a, b) => (a.next_run ?? '￿').localeCompare(b.next_run ?? '￿') || a.name.localeCompare(b.name))
}

export type CategoryRow = { category: string; spent: number; budget: number; share: number; paused: boolean }

/** Budget per category with its queue's paused flag, biggest share of its cap first. */
export function categoryRows(budget: Budget | undefined, paused: Record<string, { paused: boolean }> | undefined): CategoryRow[] {
  return Object.entries(budget?.by_category ?? {}).map(([category, c]) => ({
    category, spent: c.spent, budget: c.budget, share: c.budget > 0 ? c.spent / c.budget : 0,
    paused: !!paused?.[category]?.paused,
  })).sort((a, b) => b.share - a.share || a.category.localeCompare(b.category))
}

/** "in 5 min", "2 h ago": relative to `now`, for a glance (the title keeps the timestamp).
 *  A timestamp without a zone is read as the browser's local time. The vessel writes most of them
 *  with datetime.now() (its machine's local time), so they're right when the browser shares its zone. */
export function relTime(iso: string | null | undefined, now: number = Date.now()): string {
  if (!iso) return '—'
  const t = Date.parse(iso)
  if (Number.isNaN(t)) return iso
  const s = Math.round((t - now) / 1000), a = Math.abs(s)
  const v = a < 60 ? `${a} s` : a < 3600 ? `${Math.round(a / 60)} min` : a < 86400 ? `${Math.round(a / 3600)} h` : `${Math.round(a / 86400)} d`
  return s >= 0 ? `in ${v}` : `${v} ago`
}

// Chains

/** Nodes in prompt order, with the tokens the enabled ones add up to. */
export function chainSummary(nodes: ChainNode[]): { ordered: ChainNode[]; enabledTokens: number; enabled: number } {
  const ordered = [...nodes].sort((a, b) => a.order_index - b.order_index)
  const on = ordered.filter(n => n.enabled)
  return { ordered, enabled: on.length, enabledTokens: on.reduce((t, n) => t + (n.token_estimate ?? 0), 0) }
}

/** A node's conditions in words: "phase = evening", "time 22:00–06:00". */
export function conditionText(c: ChainNode['conditions'][number]): string {
  if (c.start || c.end) return `${c.type} ${c.start ?? ''}–${c.end ?? ''}`
  if (c.phase) return `${c.type} ${c.op} ${c.phase}`
  const v = c.value === undefined || c.value === null ? '' : ` ${typeof c.value === 'string' ? c.value : JSON.stringify(c.value)}`
  return `${c.key ?? c.type} ${c.op}${v}`
}

/** A test case result, ordered so failures come first: fail, error, warning, then the rest. */
const RESULT_ORDER: Record<string, number> = { fail: 0, error: 1, warning: 2, skip: 3, pass: 4 }
export function failuresFirst<T extends { result: string; test_name: string }>(rows: T[]): T[] {
  return [...rows].sort((a, b) => (RESULT_ORDER[a.result] ?? 5) - (RESULT_ORDER[b.result] ?? 5)
    || a.test_name.localeCompare(b.test_name))
}

/** Each probe's latest score and how many runs it appeared in, from runs newest first. Only
 *  scores: a run's answers are the daemon's own words and never reach this tool. */
export type ProbeRow = { id: string; name: string; category: string; latest: number | null;
  alignment: string | null; runs: number; trend: number[] }
export function probeRows(probes: { id: string; name: string; category: string }[],
  runs: { probe_results: { probe_id: string; score: number; alignment_level: string }[] }[]): ProbeRow[] {
  return probes.map(p => {
    const hits = runs.flatMap(r => r.probe_results.filter(x => x.probe_id === p.id))
    return { id: p.id, name: p.name, category: p.category, latest: hits[0]?.score ?? null,
      alignment: hits[0]?.alignment_level ?? null, runs: hits.length, trend: hits.map(h => h.score).reverse() }
  }).sort((a, b) => a.category.localeCompare(b.category) || a.name.localeCompare(b.name))
}

export const pct = (n: number | null | undefined) => (n == null || Number.isNaN(n) ? '—' : `${Math.round(n * 100)}%`)
