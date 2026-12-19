// What the views compute from the routes' answers, kept apart from React so it's tested.
import type { CallSite, Lever, Usage } from './api'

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
