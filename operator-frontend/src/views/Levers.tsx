// layouts/operator/levers.oph. Read-only: features.py keeps lever writes off HTTP on purpose.
import { useState } from 'react'
import type { AccessError, Autonomy, Features, Lever } from '../api'
import { countOn, envLine, filterLevers, isOverridden, leverTags } from '../logic'
import { useGet } from '../useGet'

export function Levers({ onAccess }: { onAccess: (e: AccessError) => void }) {
  const features = useGet<Features>('/admin/features', onAccess)
  const autonomy = useGet<Autonomy>('/admin/autonomy?log=20', onAccess)
  const [search, setSearch] = useState('')
  const [tag, setTag] = useState('')
  const [overriddenOnly, setOverriddenOnly] = useState(false)
  const [selected, setSelected] = useState<string | null>(null)

  if (features.error) return <p className="error">Levers didn't load: {features.error.message}</p>
  if (!features.data) return <p className="muted">Loading levers…</p>
  const all = features.data.levers
  const rows = filterLevers(all, { search, tag, overriddenOnly })
  const detail = all.find(l => l.name === selected) ?? null

  return (
    <div className="view">
      <div className="card banner" data-component="ProfileBanner">
        Profile <b>{features.data.profile}</b>. Levers are read-only here: set the env var and restart the vessel.
      </div>
      <div className="row" data-component="LeverFilter">
        <input placeholder="Search name, description, env var" value={search} onChange={e => setSearch(e.target.value)} />
        <select value={tag} onChange={e => setTag(e.target.value)} aria-label="Group">
          <option value="">All groups</option>
          {leverTags(all).map(t => <option key={t} value={t}>{t}</option>)}
        </select>
        <label><input type="checkbox" checked={overriddenOnly} onChange={e => setOverriddenOnly(e.target.checked)} /> only set by hand</label>
        <span className="muted" data-component="LeverCount">{all.length} levers, {countOn(all)} on{rows.length !== all.length ? ` · ${rows.length} shown` : ''}</span>
      </div>
      <div className="split">
        <table className="levers" data-component="LeverTable">
          <thead><tr><th>Lever</th><th>Effective</th><th>Source</th><th>Default</th></tr></thead>
          <tbody>
            {rows.map(l => (
              <tr key={l.name} className={l.name === selected ? 'sel' : ''} onClick={() => setSelected(l.name)} tabIndex={0}
                  onKeyDown={e => { if (e.key === 'Enter') setSelected(l.name) }}>
                <td><code>{l.name}</code></td>
                <td><span className={l.enabled ? 'on' : 'off'}>{l.enabled ? 'on' : 'off'}</span></td>
                <td className={isOverridden(l) ? 'warn' : 'muted'}>{l.source}</td>
                <td className="muted">{l.default ? 'on' : 'off'}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <LeverDetail lever={detail} />
      </div>
      <AutonomyCard state={autonomy.data} error={autonomy.error} />
    </div>
  )
}

function LeverDetail({ lever }: { lever: Lever | null }) {
  if (!lever) return <aside className="card detail muted" data-component="LeverDetail">Pick a lever to see what it starts.</aside>
  return (
    <aside className="card detail" data-component="LeverDetail">
      <h3><code>{lever.name}</code></h3>
      <p>{lever.description || <span className="muted">No description.</span>}</p>
      {lever.where && <p><span className="muted">Checked at</span> <code>{lever.where}</code></p>}
      {lever.tags.length > 0 && <p className="muted">{lever.tags.join(' · ')}</p>}
      <p><span className="muted">To turn it {lever.enabled ? 'off' : 'on'}:</span> <code>{envLine(lever)}</code>, then restart.</p>
    </aside>
  )
}

function AutonomyCard({ state, error }: { state: Autonomy | null; error: Error | null }) {
  return (
    <div className="card" data-component="AutonomyCard">
      <h3>Autonomy</h3>
      {error && <p className="error">Didn't load: {error.message}</p>}
      {state && <>
        <p>
          STOP: {state.stopped.length ? <b className="off">{state.all_stopped ? 'everything stopped' : state.stopped.join(', ')}</b> : 'nothing stopped'}
          {' · '}rate limit: {state.calls_per_hour ? `${state.calls_per_hour} model calls per piece per hour` : 'none'}
        </p>
        <p className="muted">Pressing STOP stays with <code>python -m autonomy stop</code> on the machine; this view only reads.</p>
        {state.log.length ? <pre className="log">{state.log.join('\n')}</pre> : <p className="muted">The log is empty.</p>}
      </>}
    </div>
  )
}
