// layouts/operator/spend.oph. Read-only in this first slice: the routing editor's writes
// (PUT/DELETE /admin/llm-config) stay in admin-frontend's Settings until this view takes them over.
import { useState } from 'react'
import type { AccessError, Budget, Health, LlmConfig } from '../api'
import { money, spendRows, totalCost } from '../logic'
import { useGet } from '../useGet'

const WINDOWS = [1, 7, 30]

export function Spend({ onAccess }: { onAccess: (e: AccessError) => void }) {
  const [days, setDays] = useState(1)
  const config = useGet<LlmConfig>(`/admin/llm-config?days=${days}`, onAccess)
  const budget = useGet<Budget>('/admin/scheduler/budget', onAccess)
  const health = useGet<Health>('/admin/system/health', onAccess)
  const rows = config.data ? spendRows(config.data.call_sites, config.data.other_usage) : []
  const failing = rows.filter(r => r.failures > 0)

  return (
    <div className="view">
      <div className="split even">
        <div className="card" data-component="SpendToday">
          <h3>Today's autonomous budget</h3>
          {budget.error ? <p className="error">{budget.error.message}</p> : budget.data ? <>
            <p className="big">{money(budget.data.total_spent)} <span className="muted">of {money(budget.data.daily_budget_usd)}</span></p>
            <p className="muted">{money(budget.data.total_remaining)} left. The scheduler's own budget; chat isn't counted here.</p>
          </> : <p className="muted">Loading…</p>}
        </div>
        <div className="card" data-component="Health">
          <h3>Health</h3>
          {health.error ? <p className="error">{health.error.message}</p> : health.data ? <>
            <p><span className={health.data.status === 'healthy' ? 'on' : 'off'}>{health.data.status}</span></p>
            <p>{Object.entries(health.data.components).map(([k, ok]) =>
              <span key={k} className={`pill ${ok ? 'on' : 'off'}`}>{k}</span>)}</p>
          </> : <p className="muted">Loading…</p>}
        </div>
      </div>
      <div className="card" data-component="SpendByCallSite">
        <div className="row">
          <h3>Spend by call site</h3>
          <select value={days} onChange={e => setDays(Number(e.target.value))} aria-label="Window">
            {WINDOWS.map(d => <option key={d} value={d}>{d === 1 ? 'last day' : `last ${d} days`}</option>)}
          </select>
          {config.data && <span className="muted">{money(totalCost(rows))} across {rows.length} sites</span>}
        </div>
        {config.error ? <p className="error">{config.error.message}</p> : !config.data ? <p className="muted">Loading…</p> :
          rows.length === 0 ? <p className="muted">No model calls in this window.</p> :
          <table>
            <thead><tr><th>Call site</th><th>Model</th><th className="num">Calls</th><th className="num">Tokens</th><th className="num">Cost</th></tr></thead>
            <tbody>{rows.map(r => (
              <tr key={r.site}>
                <td><code>{r.site}</code>{r.pinned && <span className="pill">pinned</span>}{r.overridden && <span className="pill warn">override</span>}</td>
                <td className={r.registered ? '' : 'muted'}>{r.model}</td>
                <td className="num">{r.calls}</td>
                <td className="num">{r.tokens.toLocaleString()}</td>
                <td className="num">{money(r.cost)}</td>
              </tr>))}
            </tbody>
          </table>}
        <p className="muted">Changing a call site's model is still in admin-frontend (Settings › LLM) for now.</p>
      </div>
      <div className="card" data-component="FailedCalls">
        <h3>Failed calls</h3>
        {!config.data ? <p className="muted">{config.error ? '—' : 'Loading…'}</p> :
          failing.length === 0 ? <p className="muted">None in this window.</p> :
          <table>
            <thead><tr><th>Call site</th><th className="num">Failed</th><th className="num">Rate</th></tr></thead>
            <tbody>{failing.map(r => (
              <tr key={r.site}><td><code>{r.site}</code></td><td className="num">{r.failures}</td>
                <td className="num">{(r.failureRate * 100).toFixed(1)}%</td></tr>))}
            </tbody>
          </table>}
      </div>
    </div>
  )
}
