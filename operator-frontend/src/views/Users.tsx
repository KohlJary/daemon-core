// layouts/operator/users.oph, read-only in this first slice. Approve, reject, admin status and
// set-password stay in admin-frontend until this view takes them over. The daemon's own notes
// about people (/admin/users/{id}/observations, /model, /relationship) aren't shown: they're
// its mind, headed for Babelr's Mind plugin (a call for Kohl on Plans 5a2d9d07).
import type { AccessError, PendingUser, User } from '../api'
import { useGet } from '../useGet'

const day = (s: string | null) => (s ? s.slice(0, 10) : '—')

export function Users({ onAccess }: { onAccess: (e: AccessError) => void }) {
  const users = useGet<{ users: User[] }>('/admin/users', onAccess)
  const pending = useGet<{ users: PendingUser[] }>('/admin/users/pending', onAccess)
  return (
    <div className="view">
      <div className="card" data-component="PendingUsers">
        <h3>Waiting for approval</h3>
        {pending.error ? <p className="error">{pending.error.message}</p> : !pending.data ? <p className="muted">Loading…</p> :
          pending.data.users.length === 0 ? <p className="muted">Nobody is waiting.</p> :
          <table>
            <thead><tr><th>Name</th><th>Email</th><th>Why</th><th>Asked</th></tr></thead>
            <tbody>{pending.data.users.map(u => (
              <tr key={u.id}><td>{u.display_name}</td><td>{u.email || '—'}</td>
                <td>{u.registration_reason || <span className="muted">—</span>}</td><td>{day(u.created_at)}</td></tr>))}
            </tbody>
          </table>}
      </div>
      <div className="card" data-component="UserTable">
        <h3>Users</h3>
        {users.error ? <p className="error">{users.error.message}</p> : !users.data ? <p className="muted">Loading…</p> :
          <table>
            <thead><tr><th>Name</th><th>Admin</th><th>Password</th><th>Since</th></tr></thead>
            <tbody>{[...users.data.users].sort((a, b) => a.display_name.localeCompare(b.display_name)).map(u => (
              <tr key={u.id}><td>{u.display_name}</td><td>{u.is_admin ? 'yes' : ''}</td>
                <td className="muted">{u.has_password ? 'set' : 'none'}</td><td>{day(u.created_at)}</td></tr>))}
            </tbody>
          </table>}
        <p className="muted">Approving, rejecting and passwords are still in admin-frontend for now.</p>
      </div>
    </div>
  )
}
