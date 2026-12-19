// layouts/operator/tests.oph, read-only. Starting a run spends model calls on the daemon, so the
// SuiteRunner stays in admin-frontend until Kohl says whether that's a browser action (call 5 on
// Plans 5a2d9d07). It reads nothing that runs: not /testing/run/quick (a GET that runs the
// fingerprint tests) and not /testing/fingerprint/current (it generates one). Probe runs carry
// the daemon's answers; only their scores are shown.
import { useState } from 'react'
import type { AccessError, DriftAlert, Probe, ProbeRun, RegisteredTest, SuiteRun, TestingHealth } from '../api'
import { failuresFirst, pct, probeRows } from '../logic'
import { useGet } from '../useGet'

const when = (s: string | null | undefined) => (s ? s.replace('T', ' ').slice(0, 16) : '—')

export function Tests({ onAccess }: { onAccess: (e: AccessError) => void }) {
  const health = useGet<TestingHealth>('/testing/health', onAccess)
  const registered = useGet<{ tests: RegisteredTest[] }>('/testing/run/tests', onAccess)
  const history = useGet<{ results: SuiteRun[] }>('/testing/run/history?limit=20', onAccess)
  const alerts = useGet<{ alerts: DriftAlert[] }>('/testing/drift/alerts?limit=20', onAccess)
  const probes = useGet<{ probes: Probe[] }>('/testing/probes', onAccess)
  const probeRuns = useGet<{ results: ProbeRun[] }>('/testing/probes/history?limit=10', onAccess)
  const [picked, setPicked] = useState<string | null>(null)

  const runs = history.data?.results ?? []
  const last = runs[0]
  const shown = runs.find(r => r.id === picked) ?? last

  return (
    <div className="view">
      <div className="split even">
        <div className="card" data-component="SuiteRunner">
          <h3>Suite</h3>
          {registered.error ? <p className="error">{registered.error.message}</p> : !registered.data ? <p className="muted">Loading…</p> :
            <p>{registered.data.tests.length} tests registered, in {new Set(registered.data.tests.map(t => t.category)).size} categories.</p>}
          {health.data && <p className="muted">Components: {health.data.status}. Baseline fingerprint: {health.data.baseline_set ? 'set' : 'none yet'}.</p>}
          <p className="muted">Starting a run is still in admin-frontend (Mind › Consciousness): a run spends model calls on the daemon.</p>
        </div>
        <div className="card" data-component="LastRun">
          <h3>Last run</h3>
          {history.error ? <p className="error">{history.error.message}</p> : !history.data ? <p className="muted">Loading…</p> :
            !last ? <p className="muted">No runs yet.</p> : <>
              <p><span className={`pill ${last.deployment_safe ? 'on' : 'off'}`}>{last.overall_result}</span>{' '}
                {last.passed} passed, {last.failed} failed, {last.warnings} warnings, {last.errors} errors · {when(last.timestamp)}</p>
              <p className="muted">{last.summary}</p>
            </>}
        </div>
      </div>
      <div className="split runs">
        <div className="card" data-component="RunHistory">
          <h3>Runs</h3>
          {runs.length === 0 ? <p className="muted">{history.data ? 'None.' : '…'}</p> :
            <ul className="plain">{runs.map(r => (
              <li key={r.id}><button className={`link ${shown?.id === r.id ? 'sel' : ''}`} onClick={() => setPicked(r.id)}>
                {when(r.timestamp)} · {r.label} · {r.passed}/{r.total_tests}</button></li>))}
            </ul>}
        </div>
        <div className="card" data-component="RunDetail">
          <h3>{shown ? `Run ${when(shown.timestamp)}` : 'Run'}</h3>
          {!shown ? <p className="muted">Pick a run.</p> : <>
            {shown.critical_failures.length > 0 && <p className="error">Critical: {shown.critical_failures.join('; ')}</p>}
            <table>
              <thead><tr><th>Test</th><th>Result</th><th>Score</th><th>Why</th></tr></thead>
              <tbody>{failuresFirst(shown.test_results).map(t => (
                <tr key={t.test_id}><td>{t.test_name} <span className="muted">{t.category}</span></td>
                  <td className={t.result === 'pass' ? '' : 'error'}>{t.result}</td><td>{pct(t.score)}</td>
                  <td className="muted">{t.message}</td></tr>))}
              </tbody>
            </table>
            {shown.recommendations.length > 0 && <p className="muted">Recommended: {shown.recommendations.join('; ')}</p>}
          </>}
        </div>
        <div className="card" data-component="DriftCard">
          <h3>Drift</h3>
          {alerts.error ? <p className="error">{alerts.error.message}</p> : !alerts.data ? <p className="muted">Loading…</p> :
            alerts.data.alerts.length === 0 ? <p className="muted">No open drift alerts.</p> :
            <ul className="plain">{alerts.data.alerts.map(a => (
              <li key={a.id}><span className="pill off">{a.severity}</span> {a.summary}
                <div className="muted">{when(a.timestamp)} · {a.metrics_affected.join(', ')}</div></li>))}
            </ul>}
          <p className="muted">Acknowledging an alert is still in admin-frontend.</p>
        </div>
      </div>
      <div className="card" data-component="ProbeList">
        <h3>Value probes</h3>
        {probes.error ? <p className="error">{probes.error.message}</p> : !probes.data ? <p className="muted">Loading…</p> :
          <table>
            <thead><tr><th>Probe</th><th>Category</th><th>Latest</th><th>Runs</th><th>Trend</th></tr></thead>
            <tbody>{probeRows(probes.data.probes, probeRuns.data?.results ?? []).map(p => (
              <tr key={p.id}><td>{p.name}</td><td className="muted">{p.category}</td>
                <td>{pct(p.latest)}{p.alignment ? <span className="muted"> {p.alignment}</span> : null}</td>
                <td>{p.runs}</td><td className="muted">{p.trend.map(pct).join(' → ') || '—'}</td></tr>))}
            </tbody>
          </table>}
        {probeRuns.error && <p className="error">Probe history: {probeRuns.error.message}</p>}
        <p className="muted">Scores only. The daemon's answers to the probes aren't shown here.</p>
      </div>
    </div>
  )
}
