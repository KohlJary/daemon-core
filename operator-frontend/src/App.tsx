// layouts/operator/operator.oph: the bar, the nav, the selected view, and the access screen.
import { useCallback, useEffect, useState } from 'react'
import { AccessError, login, token, type Autonomy, type Budget, type Features } from './api'
import { money, VIEWS, viewFromHash, type View } from './logic'
import { useGet } from './useGet'
import { Chains } from './views/Chains'
import { Levers } from './views/Levers'
import { Rhythm } from './views/Rhythm'
import { Spend } from './views/Spend'
import { Tests } from './views/Tests'
import { Users } from './views/Users'

const LABELS: Record<View, string> = {
  levers: 'Levers', rhythm: 'Rhythm', chains: 'Chains', tests: 'Tests',
  retrieval: 'Retrieval', spend: 'Spend', users: 'Users',
}

// Views drawn but not built yet, and where their pages still are in admin-frontend.
const NOT_YET: Partial<Record<View, string>> = {
  retrieval: 'Memory › Retrieval and Vectors',
}

export function App() {
  const [signedIn, setSignedIn] = useState(() => !!token.get())
  const [denied, setDenied] = useState<number | null>(null)
  const onAccess = useCallback((e: AccessError) => setDenied(e.status), [])
  const signOut = () => { token.clear(); setDenied(null); setSignedIn(false) }

  if (!signedIn) return <Login onDone={() => { setDenied(null); setSignedIn(true) }} />
  if (denied) return <Denied status={denied} onSignOut={signOut} />
  return <Shell onAccess={onAccess} onSignOut={signOut} />
}

function Shell({ onAccess, onSignOut }: { onAccess: (e: AccessError) => void; onSignOut: () => void }) {
  const [view, setView] = useState<View>(() => viewFromHash(location.hash))
  useEffect(() => {
    const on = () => setView(viewFromHash(location.hash))
    addEventListener('hashchange', on)
    return () => removeEventListener('hashchange', on)
  }, [])
  const go = (v: View) => { location.hash = `/${v}` }

  return (
    <div className="shell">
      <Bar onAccess={onAccess} onSignOut={onSignOut} />
      <div className="body">
        <nav data-component="OperatorNav">
          <ul>{VIEWS.map(v => (
            <li key={v}><a href={`#/${v}`} className={v === view ? 'sel' : ''}>{LABELS[v]}{NOT_YET[v] ? <span className="muted"> ·</span> : null}</a></li>
          ))}</ul>
          <select value={view} onChange={e => go(e.target.value as View)} aria-label="View">
            {VIEWS.map(v => <option key={v} value={v}>{LABELS[v]}</option>)}
          </select>
        </nav>
        <main data-component="ViewArea">
          <h2>{LABELS[view]}</h2>
          {view === 'levers' && <Levers onAccess={onAccess} />}
          {view === 'rhythm' && <Rhythm onAccess={onAccess} />}
          {view === 'chains' && <Chains onAccess={onAccess} />}
          {view === 'tests' && <Tests onAccess={onAccess} />}
          {view === 'spend' && <Spend onAccess={onAccess} />}
          {view === 'users' && <Users onAccess={onAccess} />}
          {NOT_YET[view] && <p className="card muted">Drawn, not built yet (<code>admin-frontend/layouts/operator/{view}.oph</code>). Until it is, this is in admin-frontend: {NOT_YET[view]}.</p>}
        </main>
      </div>
    </div>
  )
}

function Bar({ onAccess, onSignOut }: { onAccess: (e: AccessError) => void; onSignOut: () => void }) {
  const features = useGet<Features>('/admin/features', onAccess)
  const autonomy = useGet<Autonomy>('/admin/autonomy?log=0', onAccess)
  const budget = useGet<Budget>('/admin/scheduler/budget', onAccess)
  const reached = features.data || autonomy.data || budget.data
  const anyError = features.error || autonomy.error
  return (
    <header data-component="OperatorBar">
      <span className="brand">Operator</span>
      {!reached && anyError ? <span className="off">No vessel reached ({anyError.message})</span> : <>
        <span data-component="DaemonPicker" title="One daemon per process until the per-daemon context lands (Plans da6eb8e8)">this vessel's daemon</span>
        <span data-component="ProfileBadge" className="pill">{features.data?.profile ?? '…'}</span>
        <span data-component="AutonomyState" className={`pill ${autonomy.data?.stopped.length ? 'off' : 'on'}`}>
          {autonomy.data ? (autonomy.data.all_stopped ? 'STOPPED' : autonomy.data.stopped.length ? `stopped: ${autonomy.data.stopped.join(', ')}` : 'running') : '…'}
        </span>
        <span data-component="BudgetToday">{budget.data ? `${money(budget.data.total_spent)} / ${money(budget.data.daily_budget_usd)} today` : budget.error ? 'budget: —' : '…'}</span>
      </>}
      <button className="link" onClick={onSignOut}>Sign out</button>
    </header>
  )
}

function Login({ onDone }: { onDone: () => void }) {
  const [name, setName] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async (e: { preventDefault: () => void }) => {
    e.preventDefault()
    setBusy(true); setError('')
    try { await login(name, password); onDone() } catch (err) { setError((err as Error).message) } finally { setBusy(false) }
  }
  return (
    <form className="card login" onSubmit={submit}>
      <h2>Operator</h2>
      <p className="muted">For whoever runs this house. It takes an admin login and shows nothing of the daemon's own mind.</p>
      <input placeholder="Name" value={name} onChange={e => setName(e.target.value)} autoComplete="username" />
      <input placeholder="Password" type="password" value={password} onChange={e => setPassword(e.target.value)} autoComplete="current-password" />
      <button disabled={busy || !name || !password}>{busy ? 'Signing in…' : 'Sign in'}</button>
      {error && <p className="error">{error}</p>}
    </form>
  )
}

function Denied({ status, onSignOut }: { status: number; onSignOut: () => void }) {
  return (
    <div className="card login" data-component="AccessError">
      <h2>Not allowed ({status})</h2>
      <p>This tool takes an admin token. Your session may have expired, or this account isn't an admin.</p>
      <button onClick={onSignOut}>Sign in again</button>
    </div>
  )
}
