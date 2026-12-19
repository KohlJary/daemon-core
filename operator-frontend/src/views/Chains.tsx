// layouts/operator/chains.oph, read-only and without the prompt preview. The preview
// (POST /admin/chains/{id}/preview) assembles the daemon's identity snippets and retrieved
// memories, which is its mind rather than the operator's; whether the operator may see that is a
// call on Plans 5a2d9d07. Reordering, toggling and duplicating stay in admin-frontend.
// Only the active chain is read: GET /admin/chains and /templates seed defaults when they run.
import { useState } from 'react'
import { HttpError, type AccessError, type Chain, type Daemon } from '../api'
import { chainSummary, conditionText, relTime } from '../logic'
import { useGet } from '../useGet'

type P = { onAccess: (e: AccessError) => void }

export function Chains({ onAccess }: P) {
  const daemons = useGet<{ daemons: Daemon[] }>('/admin/daemons', onAccess)
  const [picked, setPicked] = useState<string | null>(null)
  const list = daemons.data?.daemons ?? []
  const id = picked ?? list[0]?.id ?? null
  return (
    <div className="view">
      <div className="row" data-component="ChainList">
        <span className="muted">Daemon</span>
        <select value={id ?? ''} onChange={e => setPicked(e.target.value)} aria-label="Daemon" disabled={list.length < 2}>
          {list.map(d => <option key={d.id} value={d.id}>{d.name || d.label}</option>)}
        </select>
        {daemons.error && <span className="error">{daemons.error.message}</span>}
      </div>
      {id && <ActiveChain key={id} daemonId={id} onAccess={onAccess} />}
    </div>
  )
}

function ActiveChain({ daemonId, onAccess }: { daemonId: string } & P) {
  const chain = useGet<Chain>(`/admin/chains/active?daemon_id=${encodeURIComponent(daemonId)}`, onAccess)
  if (chain.error instanceof HttpError && chain.error.status === 404)
    return <p className="card muted">This daemon has no active prompt chain, so its prompt is built the default way.</p>
  if (chain.error) return <p className="error">{chain.error.message}</p>
  if (!chain.data) return <p className="muted">Loading…</p>
  const c = chain.data
  const { ordered, enabled, enabledTokens } = chainSummary(c.nodes)
  return <>
    <div className="card">
      <h3>{c.name} <span className="pill on">active</span></h3>
      {c.description && <p>{c.description}</p>}
      <p className="muted">{ordered.length} nodes, {enabled} on, about {enabledTokens.toLocaleString()} tokens before conditions
        {' · '}changed {relTime(c.updated_at)}</p>
    </div>
    <div className="card" data-component="NodeList">
      <table>
        <thead><tr><th>#</th><th>Node</th><th>Category</th><th>When</th><th className="num">Tokens</th></tr></thead>
        <tbody>{ordered.map((n, i) => (
          <tr key={n.id} className={n.enabled ? '' : 'muted'}>
            <td className="muted">{i + 1}</td>
            <td><code>{n.template_slug}</code>{n.template_name && n.template_name !== n.template_slug ? <span className="muted"> {n.template_name}</span> : null}
              {!n.enabled && <span className="pill">off</span>}{n.locked && <span className="pill">locked</span>}</td>
            <td className="muted">{n.template_category ?? ''}</td>
            <td>{n.conditions.length ? n.conditions.map(conditionText).join('; ') : <span className="muted">always</span>}</td>
            <td className="num">{n.token_estimate ?? '—'}</td>
          </tr>))}
        </tbody>
      </table>
      <p className="muted">Reordering, switching nodes and the prompt preview are still in admin-frontend (Architecture).</p>
    </div>
  </>
}
