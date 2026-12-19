// Every call the operator tool makes. All of them need an admin token; none writes anything
// except login. The fields here are the ones backend/tests/smoke/test_operator_contract.py
// checks the routes still serve: change both together.

export type Lever = {
  name: string
  enabled: boolean
  source: string
  default: boolean
  env_var: string
  tags: string[]
  description: string
  where: string
}
export type Features = { profile: string; levers: Lever[] }
export type Autonomy = { stopped: string[]; all_stopped: boolean; calls_per_hour: number | null; log: string[] }
export type Budget = {
  daily_budget_usd: number
  total_spent: number
  total_remaining: number
  by_category: Record<string, { budget: number; spent: number; remaining: number }>
}
export type Usage = { calls: number; input_tokens: number; output_tokens: number; cost_usd: number;
  failures?: { failures: number; lost: number; rejected: number }; failure_rate?: number }
export type Assignment = { provider: string; model_id: string }
export type CallSite = { call_site: string; effective: Assignment | null; override: Assignment | null;
  pinned: boolean; pinned_reason?: string | null; usage: Usage }
export type LlmConfig = { days: number; call_sites: CallSite[]; other_usage: Record<string, Usage> }
export type Health = { status: string; components: Record<string, boolean> }
export type User = { id: string; display_name: string; created_at: string | null; is_admin: boolean; has_password: boolean }
export type PendingUser = { id: string; display_name: string; email?: string | null;
  registration_reason?: string | null; created_at: string | null }

export class AccessError extends Error {
  constructor(public status: number) { super(`HTTP ${status}`) }
}

const TOKEN_KEY = 'operator.token'
export const token = {
  get: () => sessionStorage.getItem(TOKEN_KEY),
  set: (t: string) => sessionStorage.setItem(TOKEN_KEY, t),
  clear: () => sessionStorage.removeItem(TOKEN_KEY),
}

export async function get<T>(path: string): Promise<T> {
  const t = token.get()
  const r = await fetch(path, { headers: t ? { Authorization: `Bearer ${t}` } : {} })
  if (r.status === 401 || r.status === 403) throw new AccessError(r.status)
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`)
  return r.json() as Promise<T>
}

export async function login(username: string, password: string): Promise<void> {
  const r = await fetch('/admin/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  })
  if (!r.ok) throw new Error(r.status === 401 ? 'Wrong name or password.' : `Login failed: HTTP ${r.status}`)
  const body = await r.json() as { token: string; is_admin?: boolean }
  if (!body.is_admin) throw new Error('That account isn\'t an admin. This tool takes an admin login.')
  token.set(body.token)
}
