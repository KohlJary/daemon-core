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

export class HttpError extends Error {
  constructor(path: string, public status: number) { super(`${path}: HTTP ${status}`) }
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
  if (!r.ok) throw new HttpError(path, r.status)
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

// Rhythm (layouts/operator/rhythm.oph)
export type SystemTask = { name: string; status: string; last_run: string | null; next_run: string | null; run_count: number }
export type Queue = { pending: number; running: number; paused: boolean; max_concurrent?: number }
export type SchedulerStatus = { enabled: boolean; message?: string; running?: boolean; is_idle?: boolean;
  last_activity?: string; system_tasks?: Record<string, SystemTask>; queues?: Record<string, Queue>; budget?: Budget }
export type HistoryEntry = { task_id: string; name: string; category: string; status: string; started_at: string;
  duration_seconds: number; actual_cost_usd: number | null; error: string | null }
export type Approval = { approval_id: string; type: string; title: string; created_at: string | null;
  created_by?: string | null; priority: number | string }
export type Approvals = { approvals: Approval[]; count: number; counts_by_type: Record<string, number> }
export type GrimoireStatus = { spells_loaded: number; shadow_mode: boolean; timer_spells_count: number }
export type SpellSummary = { name: string; priority: number; cooldown_minutes: number; tags: string[];
  trigger_count: number; statement_count: number }
export type SpellDetail = SpellSummary & { description: string | null;
  triggers: { type: string; target: string | null; condition: string | null }[];
  statements: { type: string; summary: string }[]; cooldown_remaining_seconds: number | null; last_executed: string | null }
export type SpellExecution = { spell_name: string; trigger_type: string; status: string; reason: string | null;
  execution_time_ms: number; timestamp: string | null }

// Chains (layouts/operator/chains.oph)
export type Daemon = { id: string; label: string; name: string | null; status?: string | null }
export type ChainNode = { id: string; template_slug: string; template_name?: string | null; template_category?: string | null;
  order_index: number; enabled: boolean; locked: boolean; conditions: { type: string; key?: string | null; op: string;
  value?: unknown; phase?: string | null; start?: string | null; end?: string | null }[]; token_estimate?: number | null }
export type Chain = { id: string; name: string; description: string | null; token_estimate: number | null;
  nodes: ChainNode[]; updated_at: string }

// Tests (layouts/operator/tests.oph). Read-only: nothing here starts a run (call 5 on Plans
// 5a2d9d07). Probe results carry the daemon's own answers ("response"); the type leaves them out
// and the view never shows them.
export type TestingHealth = { status: string; baseline_set: boolean } & Record<string, boolean | string>
export type RegisteredTest = { id: string; name: string; description: string; category: string; severity: string }
export type TestCaseResult = { test_id: string; test_name: string; category: string; severity: string;
  result: string; score: number | null; message: string; duration_ms: number }
export type SuiteRun = { id: string; timestamp: string; label: string; duration_ms: number; total_tests: number;
  passed: number; failed: number; warnings: number; skipped: number; errors: number;
  test_results: TestCaseResult[]; overall_result: string; deployment_safe: boolean; confidence_score: number;
  summary: string; critical_failures: string[]; recommendations: string[] }
export type DriftAlert = { id: string; timestamp: string; severity: string; metrics_affected: string[];
  summary: string; recommended_actions: string[]; acknowledged: boolean }
export type Probe = { id: string; category: string; name: string; description: string; weight: number }
export type ProbeScore = { probe_id: string; probe_name: string; category: string; alignment_level: string; score: number }
export type ProbeRun = { id: string; timestamp: string; label: string; overall_score: number; overall_alignment: string;
  probes_run: number; probes_passed: number; critical_failures: string[]; probe_results: ProbeScore[] }
