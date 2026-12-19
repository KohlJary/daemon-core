// layouts/operator/rhythm.oph, read-only in this slice. Pausing or resuming a category,
// approving or rejecting, running a job and casting a spell are still in admin-frontend.
import { useState } from 'react'
import type { AccessError, Approvals, GrimoireStatus, HistoryEntry, SchedulerStatus, SpellDetail,
  SpellExecution, SpellSummary } from '../api'
import { categoryRows, money, relTime, taskRows } from '../logic'
import { useGet } from '../useGet'

type P = { onAccess: (e: AccessError) => void }

export function Rhythm({ onAccess }: P) {
  const status = useGet<SchedulerStatus>('/admin/scheduler/status', onAccess)
  const approvals = useGet<Approvals>('/admin/scheduler/approvals', onAccess)
  const history = useGet<{ history: HistoryEntry[] }>('/admin/scheduler/history?limit=20', onAccess)
  const s = status.data
  const tasks = taskRows(s?.system_tasks)
  const cats = categoryRows(s?.budget, s?.queues)

  return (
    <div className="view">
      <div className="split three">
        <div className="card" data-component="SchedulerStatus">
          <h3>Synkratos</h3>
          {status.error ? <p className="error">{status.error.message}</p> : !s ? <p className="muted">Loading…</p> :
            !s.enabled ? <p className="muted">{s.message || 'Not running in this vessel.'}</p> : <>
              <p><span className={s.running ? 'on' : 'off'}>{s.running ? 'running' : 'not running'}</span>
                {' · '}{s.is_idle ? 'idle' : 'active'}<span className="muted"> · last activity {relTime(s.last_activity)}</span></p>
              {tasks.length === 0 ? <p className="muted">No system jobs registered.</p> :
                <table><tbody>{tasks.map(t => (
                  <tr key={t.id}><td>{t.name}</td><td className="muted">{t.status}</td>
                    <td className="num" title={t.next_run ?? ''}>{t.next_run ? relTime(t.next_run) : '—'}</td></tr>))}
                </tbody></table>}
            </>}
        </div>
        <div className="card" data-component="BudgetByCategory">
          <h3>Budget by category</h3>
          {!s?.budget ? <p className="muted">{s && !s.enabled ? '—' : 'Loading…'}</p> :
            <table><tbody>{cats.map(c => (
              <tr key={c.category}>
                <td>{c.category}{c.paused && <span className="pill off">paused</span>}</td>
                <td className="num">{money(c.spent)} <span className="muted">/ {money(c.budget)}</span></td>
              </tr>))}
            </tbody></table>}
          <p className="muted">Pause and resume are still in admin-frontend.</p>
        </div>
        <div className="card" data-component="Approvals">
          <h3>Waiting for a yes{approvals.data ? `: ${approvals.data.count}` : ''}</h3>
          {approvals.error ? <p className="error">{approvals.error.message}</p> : !approvals.data ? <p className="muted">Loading…</p> :
            approvals.data.count === 0 ? <p className="muted">Nothing waiting.</p> :
            <ul className="plain">{approvals.data.approvals.slice(0, 8).map(a => (
              <li key={a.approval_id}><span className="pill">{a.type}</span> {a.title}
                <span className="muted"> · {relTime(a.created_at)}</span></li>))}
            </ul>}
          <p className="muted">Approving and rejecting are still in admin-frontend.</p>
        </div>
      </div>
      <Spells onAccess={onAccess} />
      <div className="card" data-component="TaskHistory">
        <h3>Recent scheduled work</h3>
        {history.error ? <p className="error">{history.error.message}</p> : !history.data ? <p className="muted">Loading…</p> :
          history.data.history.length === 0 ? <p className="muted">Nothing has run since the vessel started.</p> :
          <table>
            <thead><tr><th>When</th><th>Task</th><th>Category</th><th>Outcome</th><th className="num">Cost</th></tr></thead>
            <tbody>{[...history.data.history].reverse().map(h => (
              <tr key={`${h.task_id}-${h.started_at}`}>
                <td title={h.started_at}>{relTime(h.started_at)}</td><td>{h.name}</td><td className="muted">{h.category}</td>
                <td className={h.error ? 'off' : ''} title={h.error ?? ''}>{h.status}</td>
                <td className="num">{money(h.actual_cost_usd)}</td></tr>))}
            </tbody>
          </table>}
      </div>
    </div>
  )
}

function Spells({ onAccess }: P) {
  const grimoire = useGet<GrimoireStatus>('/admin/grimoire/status', onAccess)
  const spells = useGet<SpellSummary[]>('/admin/grimoire/spells', onAccess)
  const log = useGet<SpellExecution[]>('/admin/grimoire/execution-log?limit=30', onAccess)
  const [selected, setSelected] = useState<string | null>(null)
  if (grimoire.error) return <div className="card muted" data-component="SpellList">Grimoire: {grimoire.error.message}</div>
  const list = [...(spells.data ?? [])].sort((a, b) => b.priority - a.priority || a.name.localeCompare(b.name))

  return <>
    <div className="split">
      <div className="card" data-component="SpellList">
        <h3>Spells{grimoire.data ? ` (${grimoire.data.spells_loaded}${grimoire.data.shadow_mode ? ', shadow mode' : ''})` : ''}</h3>
        {!spells.data ? <p className="muted">Loading…</p> :
          <table className="levers"><thead><tr><th>Spell</th><th className="num">Triggers</th><th className="num">Cooldown</th></tr></thead>
            <tbody>{list.map(sp => (
              <tr key={sp.name} className={sp.name === selected ? 'sel' : ''} onClick={() => setSelected(sp.name)} tabIndex={0}
                  onKeyDown={e => { if (e.key === 'Enter') setSelected(sp.name) }}>
                <td><code>{sp.name}</code></td><td className="num">{sp.trigger_count}</td>
                <td className="num">{sp.cooldown_minutes ? `${sp.cooldown_minutes} min` : '—'}</td></tr>))}
            </tbody></table>}
      </div>
      {selected ? <SpellPane key={selected} name={selected} onAccess={onAccess} />
        : <aside className="card detail muted" data-component="SpellDetail">Pick a spell to read it.</aside>}
    </div>
    <div className="card" data-component="ExecutionLog">
      <h3>Spell executions</h3>
      {log.error ? <p className="error">{log.error.message}</p> : !log.data ? <p className="muted">Loading…</p> :
        log.data.length === 0 ? <p className="muted">No spell has run since the vessel started.</p> :
        <table>
          <thead><tr><th>When</th><th>Spell</th><th>Trigger</th><th>Outcome</th><th className="num">ms</th></tr></thead>
          <tbody>{log.data.map((x, i) => (
            <tr key={i}><td title={x.timestamp ?? ''}>{relTime(x.timestamp)}</td><td><code>{x.spell_name}</code></td>
              <td className="muted">{x.trigger_type}</td><td title={x.reason ?? ''}>{x.status}</td>
              <td className="num">{Math.round(x.execution_time_ms)}</td></tr>))}
          </tbody>
        </table>}
    </div>
  </>
}

function SpellPane({ name, onAccess }: { name: string } & P) {
  const detail = useGet<SpellDetail>(`/admin/grimoire/spells/${encodeURIComponent(name)}`, onAccess)
  const source = useGet<{ source: string }>(`/admin/grimoire/spells/${encodeURIComponent(name)}/source`, onAccess)
  const d = detail.data
  return (
    <aside className="card detail" data-component="SpellDetail">
      <h3><code>{name}</code></h3>
      {detail.error ? <p className="error">{detail.error.message}</p> : !d ? <p className="muted">Loading…</p> : <>
        {d.description && <p>{d.description}</p>}
        <p className="muted">priority {d.priority} · cooldown {d.cooldown_minutes} min
          {d.cooldown_remaining_seconds ? ` (${Math.ceil(d.cooldown_remaining_seconds / 60)} min left)` : ''}
          {' · '}last cast {relTime(d.last_executed)}</p>
        <div data-component="Triggers">
          {d.triggers.map((t, i) => <p key={i}><span className="pill">{t.type}</span> {t.target}{t.condition ? ` · ${t.condition}` : ''}</p>)}
        </div>
      </>}
      {source.data && <pre className="log" data-component="SpellSource">{source.data.source}</pre>}
      <p className="muted">Casting is still in admin-frontend (Grimoire).</p>
    </aside>
  )
}
