# The operator tool, drawn first

Plans 5a2d9d07 ("Babelr as the daemon frontend", phase 6: Rebuild). The rewrite of
admin-frontend as an operator-only tool, from [docs/map.md](../../../docs/map.md) and the
operator rows of [spec/babelr-daemon-frontend.md](../../../spec/babelr-daemon-frontend.md).
The drawings are the spec. The app built from them is [`operator-frontend/`](../../../operator-frontend/):
the shell, Levers, Rhythm, Spend and Users so far, all read-only; Chains, Tests and Retrieval are drawn, not built.

Everything the daemon itself would see or own (its day, its feelings, its self-model, goals,
journals, dreams, what it knows about people) is in Babelr's daemon plugins, not here. These
views are for whoever runs the house.

| File | View | Backed by (all admin token) |
|---|---|---|
| `operator.oph` | Shell: bar, nav, the view | bar: `GET /admin/features` (profile), `GET /admin/scheduler/budget`, `GET /admin/autonomy` (STOP state) |
| `levers.oph` | Levers | `GET /admin/features` (effective value, source, default per lever) |
| `rhythm.oph` | Scheduler, budget, approvals, Grimoire | `/admin/scheduler/{status,budget,history,approvals,pause,resume}`, `/admin/grimoire/{status,spells,spells/{name}/source,spells/{name}/cast,execution-log,cooldowns,timers,triggers}` |
| `chains.oph` | Prompt chains | `/admin/chains` (list, active, templates, nodes, reorder, preview) |
| `tests.oph` | Consciousness tests | `/testing/run/*`, `/testing/probes/*`, drift and fingerprints under `/testing` |
| `retrieval.oph` | Memory retrieval and vectors | `/admin/memory/{search,vectors,stats}`, `/record/traces/{session}/columns` for a turn's provenance |
| `spend.oph` | Spend, routing, health | `/admin/llm-config` and `/usage`, `/admin/system/{stats,health}`, `/admin/scheduler/budget` |
| `users.oph` | Users | `/admin/users`, `/admin/users/pending`, approve, reject, admin-status, set-password |

## What the drawings decide, and what they leave to Kohl

- **Levers stay read-only.** `routes/admin/features.py` says changing levers over HTTP is
  deliberately not exposed (set env vars and restart). The view shows the env var to set; it
  doesn't add a write. A lever write from any UI is a call (it came up for Babelr's Settings too).
- **Autonomy's STOP state and log are read-only.** `GET /admin/autonomy` (22ee8047) serves
  what STOP stops, the rate limit and the last log lines; it writes nothing. Whether the
  operator tool may also *press* STOP from the browser is a call; the drawings show state only.
- **Users loses the daemon's notes about people.** Today `/admin/users/{id}/observations`,
  `/model` and `/relationship` show the daemon's own notes in the admin tool. Those are the
  daemon's mind, so the drawing leaves them out (they'd belong to Mind, phase 3). Taking them out
  of the operator's reach is a call.
- **Spend folds in LLM routing and health**, which today live under Settings, because an
  operator reads them together. GitHub metrics and projects (spec row 42) aren't drawn: GitHub
  metrics are a daemon's own work record, and projects wait on the projects question on da6eb8e8.
- **One daemon per process today.** The bar's daemon picker shows the one; it becomes real with
  the per-daemon context (da6eb8e8).

## Not blocked by Consolidation

Consolidation's open merges (the daily view, the self-model, goals, Thymos) are all daemon-facing
views headed for Babelr. None of the seven views here depends on them.

## Regenerating

The drawings were generated with a small box script so every box has its own corners; editing
the `.oph` files by hand is fine. Check with `python3 -m ophanic parse <file>.oph` from the
Ophanic repo.
